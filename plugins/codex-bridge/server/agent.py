"""Agent mode: GPT turns in Codex. The caller names the thread; the last one used is never picked implicitly."""
from itertools import chain
from pathlib import Path
import tempfile
import threading

from direct import AppServer, RPCError, STR, setting, spec


TOOL = spec(
    "codex_ask",
    "Ask Codex. Omit thread_id for a new conversation in a fresh OS temp directory. "
    "Supply the returned thread_id only for follow-ups. For project tasks pass the project's "
    "absolute cwd. Use sandbox=workspace-write only if file creation or edits are intended. "
    "Mention skills in the prompt. Returns thread_id, cwd, ephemeral and response.",
    {"prompt": STR, "thread_id": STR,
     "cwd": {**STR, "description": "Existing absolute directory or 'temp' for a fresh one. Omit to reuse on follow-up."},
     "ephemeral": {"type": "boolean", "description": "New threads only. Default false. True keeps history in memory only."},
     "model": STR, "reasoning_effort": STR,
     "sandbox": {"type": "string", "enum": ["read-only", "workspace-write"],
                 "description": "Defaults to read-only on every call."}},
    ("prompt",))


def validate(args):
    if not isinstance(args, dict) or "prompt" not in args or args.keys() - TOOL["inputSchema"]["properties"].keys():
        raise ValueError("Provide prompt and only documented codex_ask parameters")
    for key, value in args.items():
        if key == "ephemeral":
            if type(value) is not bool:
                raise ValueError("ephemeral must be a boolean")
        elif not isinstance(value, str) or not value.strip() or "\0" in value:
            raise ValueError("Expected non-empty string: " + key)
    if args.get("sandbox", "read-only") not in ("read-only", "workspace-write"):
        raise ValueError("Use read-only or workspace-write")
    if "cwd" in args and args["cwd"] != "temp":
        directory(args["cwd"])


def directory(path):
    if not Path(path).is_absolute() or not Path(path).is_dir():
        raise ValueError("Missing working directory. Supply an existing absolute cwd or 'temp'.")
    return str(Path(path).resolve(strict=True))


def policy(mode):
    if mode == "read-only":
        return {"type": "readOnly", "networkAccess": False}
    return {"type": "workspaceWrite", "writableRoots": [], "networkAccess": False,
            "excludeTmpdirEnvVar": True, "excludeSlashTmp": True}


class Agent(AppServer):
    def __init__(self, root):
        super().__init__(root)
        self.live = {}

    def close(self):
        self.live.clear()
        super().close()

    def prepare(self, args):
        tid = args.get("thread_id")
        existing = self.live.get(tid)
        previous = existing
        if tid and not existing:
            previous = self.rpc("thread/read", threadId=tid, includeTurns=False)["thread"]
            if previous["id"] != tid or previous["ephemeral"]:
                raise ValueError("Cannot resume this thread after disconnect")
            if previous["status"]["type"] == "active":
                raise ValueError("Thread is busy")
        ephemeral = previous["ephemeral"] if previous else args.get("ephemeral", False)
        if "ephemeral" in args and args["ephemeral"] != ephemeral:
            raise ValueError("Cannot change ephemeral for an existing thread")
        target = args.get("cwd", previous["cwd"] if previous else "temp")
        cwd = (str(Path(tempfile.mkdtemp(prefix="codex-bridge-")).resolve())
               if target == "temp" else directory(target))
        if not existing:
            # Opening a thread with workspace-write makes Codex record cwd as trusted in the user's
            # config.toml, which loads the project's own .codex config. turn() grants the write access.
            options = dict(cwd=cwd, approvalPolicy="never", sandbox="read-only")
            model = args.get("model") or (previous.get("model") if previous else setting("MODEL"))
            if model:
                options["model"] = model
            if tid:
                reply = self.rpc("thread/resume", threadId=tid, excludeTurns=True, **options)
            else:
                reply = self.rpc("thread/start", ephemeral=ephemeral, **options)
            thread = reply["thread"]
            if (tid and thread["id"] != tid) or thread["ephemeral"] != ephemeral:
                raise RPCError("Unexpected thread identity or persistence setting")
            tid = thread["id"]
        return {"thread_id": tid, "cwd": cwd, "ephemeral": ephemeral}

    def turn(self, state, args):
        tid = state["thread_id"]
        options = {"threadId": tid, "cwd": state["cwd"], "approvalPolicy": "never",
                   "sandboxPolicy": policy(args.get("sandbox", "read-only")),
                   "input": [{"type": "text", "text": args["prompt"]}]}
        if "model" in args:
            options["model"] = args["model"]
        if "reasoning_effort" in args:
            options["effort"] = args["reasoning_effort"]
        early = []
        reply = self.rpc("turn/start", events=early, **options)
        turn_id = reply["turn"]["id"]
        self.live[tid] = state
        answer = None
        for msg in chain(early, self.messages()):
            p = msg.get("params", {})
            if p.get("threadId") != tid:
                continue
            if msg.get("method") == "item/completed" and p.get("turnId") == turn_id:
                if p["item"]["type"] == "agentMessage":
                    answer = p["item"]["text"]
            elif msg.get("method") == "turn/completed" and p["turn"]["id"] == turn_id:
                turn = p["turn"]
                if turn["status"] != "completed" or answer is None:
                    raise RPCError(str(turn.get("error") or "No final answer: " + turn["status"]))
                return {**state, "response": answer}

    def ask(self, args):
        validate(args)
        if self.proc and self.proc.poll() is not None:
            self.close()
        expired = threading.Event()

        def stop():
            expired.set()
            if self.proc:
                self.proc.kill()

        timer = threading.Timer(1800, stop)
        timer.start()
        state = None
        try:
            if not self.proc:
                try:
                    self.connect()
                except Exception:
                    self.close()
                    raise
            state = self.prepare(args)
            return self.turn(state, args)
        except RPCError as exc:
            if state:
                raise RPCError(f"{exc} (thread_id={state['thread_id']}, cwd={state['cwd']})") from exc
            raise
        except (OSError, KeyError, TypeError) as exc:
            self.close()
            if expired.is_set():
                raise TimeoutError("Agent timed out. Check operation before retrying.") from exc
            raise
        finally:
            timer.cancel()
            timer.join()
