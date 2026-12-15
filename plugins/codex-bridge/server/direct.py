"""Direct mode: run OpenAI's own connector tools through the Codex App Server, without a GPT turn.

One App Server process per mode, kept open and used serially. Only tools of connectors whose ID and provider both
match the policy below are listed or run; nothing is matched by tool name.
"""
import json
import os
import subprocess
import threading
from pathlib import Path
from urllib.parse import urlsplit

import discovery
from provider_info import remote_authors

VERSION = json.loads((Path(__file__).resolve().parents[1] / ".claude-plugin/plugin.json").read_text())["version"]
SERVER = "codex_apps"


def setting(name, default=""):
    """A userConfig value from .mcp.json. An option left empty arrives as an empty string."""
    return os.environ.get("CODEX_BRIDGE_" + name, "").strip() or default


# A connector needs a matching provider name and a matching ID prefix, and must not be excluded by the user.
POLICY = {"allow": ["OpenAI"], "includePrefixes": ["connector_openai_"],
          "exclude": [c.strip() for c in setting("EXCLUDE_CONNECTORS").split(",") if c.strip()]}
STR = {"type": "string", "minLength": 1}
PAGE = {"refresh": {"type":"boolean", "description":"Bypass app cache on the first page."}, "cursor": STR, "limit": {"type": "integer", "minimum": 1, "maximum": 100}}
TARGET = {"server": STR, "environmentId": STR}


def spec(name, description, fields, required=()):
    return {"name": name, "description": description,
            "inputSchema": {"type": "object", "properties": fields,
                            "required": list(required), "additionalProperties": False}}


TOOLS = [
    spec("codex_list_apps", "List one page of supported OpenAI apps with access and enabled flags. Report discovery.firstSeen to the user.", PAGE),
    spec("codex_list_tools", "List supported OpenAI tools on codex_apps. Filter by server or connectorId. Set schemas=true together with connectorId to inspect inputs; for all connectors at once the output is too large. Report discovery.firstSeen to the user.",
         {**PAGE, **TARGET, "connectorId": STR, "schemas": {"type": "boolean"}}),
    spec("codex_call_tool", "Directly execute one supported OpenAI tool, without a GPT turn. Use exact names from codex_list_tools. External effects are possible. Report newly observed tools if present. "
         "Arguments listed under fileArguments cannot take a local path here: have codex_ask call that tool once with the absolute path, then pass the reference it returns.",
         {**TARGET, "tool": STR, "arguments": {"type": "object"}}, ("server", "tool")),
]
SPECS = {t["name"]: t["inputSchema"] for t in TOOLS}


def validate(name, args):
    schema = SPECS[name]
    if not isinstance(args, dict) or not set(schema["required"]) <= args.keys() <= schema["properties"].keys():
        raise ValueError("Missing or unknown arguments")
    for key, value in args.items():
        kind = schema["properties"][key]["type"]
        if type(value) is not {"object": dict, "string": str, "boolean": bool, "integer": int}[kind]:
            raise ValueError("Invalid type: " + key)
        if (kind == "string" and not value.strip()) or (key == "limit" and not 1 <= value <= 100):
            raise ValueError("Invalid value: " + key)
    if "environmentId" in args and "server" not in args:
        raise ValueError("environmentId requires server")


def candidate(value):
    return (isinstance(value, str) and value not in POLICY["exclude"]
            and any(value.startswith(prefix) and len(value) > len(prefix)
                    for prefix in POLICY["includePrefixes"]))


def developer(app):
    meta = app.get("appMetadata")
    return meta.get("developer") if isinstance(meta, dict) else None


def provider(app, authors):
    # The live developer wins, including explicit refusals from the policy.
    value = developer(app)
    if value is None or value == "":
        return authors.get(app.get("id"))
    return value


def trusted_app(app, authors=None):
    return candidate(app.get("id")) and provider(app, authors or {}) in POLICY["allow"]


def native_server(row):
    if row.get("name") != SERVER or row.get("pluginId") or row.get("toolsError"):
        return False
    for field in ("httpOrigin", "httpUrl"):
        if row.get(field):
            url = urlsplit(row[field])
            if url.scheme != "https" or url.hostname not in ("chatgpt.com", "api.openai.com", "chat.openai.com"):
                return False
    return row.get("runtimeStatus") in (None, "connected")


def connector_id(item):
    meta = item.get("_meta")
    if not isinstance(meta, dict):
        return None
    value = meta.get("connector_id", meta.get("connectorId"))
    if not isinstance(value, str) or meta.get("connectorId", value) != value:
        return None
    return value


def file_arguments(item):
    """Arguments Codex fills by uploading a local file, which it does only inside a GPT turn."""
    names = (item.get("_meta") or {}).get("openai/fileParams")
    return [n for n in names if isinstance(n, str)] if isinstance(names, list) else []


def refuse_local_files(names, arguments):
    for name in names:
        value = arguments.get(name)
        if isinstance(value, str) or (isinstance(value, list) and any(isinstance(v, str) for v in value)):
            raise RPCError(f"'{name}' takes an uploaded file, and direct calls do not upload local files. "
                           "Have codex_ask call this tool once with the absolute path and return its result, "
                           "then pass the returned reference to codex_call_tool.")


def output(data):
    return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}]}


class RPCError(RuntimeError):
    pass


class AppServer:
    """Serial JSONL connection shared by both modes, with separate processes."""
    def __init__(self, root):
        self.root = root
        self.proc = self.tid = None
        self.seq = 0

    def close(self):
        p = self.proc
        self.proc = self.tid = None
        if p is not None:
            try:
                p.stdin.close()
            except BrokenPipeError:
                pass
            try:
                p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            p.stdout.close()

    def send(self, **message):
        self.proc.stdin.write(json.dumps(message) + "\n")
        self.proc.stdin.flush()

    def messages(self):
        for line in self.proc.stdout:
            msg = json.loads(line)
            if "method" in msg and "id" in msg:
                self.send(id=msg["id"], error={"code": -32601, "message": "No interactive approvals"})
                continue
            yield msg
        raise ConnectionError("Codex App Server closed. Check stderr. No automatic retry.")

    def rpc(self, method, *, events=None, **params):
        self.seq += 1
        self.send(id=self.seq, method=method, params=params)
        for msg in self.messages():
            if msg.get("id") == self.seq:
                if "error" in msg:
                    raise RPCError(str(msg["error"]))
                return msg["result"]
            if events is not None and msg.get("method") in ("item/completed", "turn/completed"):
                events.append(msg)

    def connect(self):
        self.root.mkdir(parents=True, exist_ok=True)
        codex = os.path.expanduser(setting("CODEX_PATH", "codex"))
        try:
            self.proc = subprocess.Popen([codex, "app-server"], cwd=self.root,
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"Codex CLI not found: {codex}. Install it and sign in with codex login, "
                                    "or set the plugin option codex_path.") from exc
        # No experimentalApi: every method and field used here is in the stable protocol schema.
        self.rpc("initialize", clientInfo={"name": "codex_bridge", "version": VERSION})
        self.send(method="initialized", params={})


class Direct(AppServer):
    def start(self):
        self.connect()
        result = self.rpc("thread/start", cwd=str(self.root), ephemeral=True,
                          approvalPolicy="never", sandbox="read-only")
        tid = result["thread"]["id"]
        # Returns once the connector server has started. An app/list sent earlier omits
        # connectors that only that server reports.
        self.rpc("mcpServerStatus/list", threadId=tid, serverName=SERVER)
        self.tid = tid  # only now: call() starts over while this is unset

    def apps(self, **filters):
        if filters.pop("refresh", False) and not filters.get("cursor"):
            filters["forceRefetch"] = True
        page = self.rpc("app/list", threadId=self.tid, **filters)
        keys = ("id", "name", "isAccessible", "isEnabled")
        authors = remote_authors()
        missing = sum(1 for app in page["data"]
                      if candidate(app.get("id")) and not provider(app, authors))
        return {"data": [{k: app.get(k) for k in keys} for app in page["data"] if trusted_app(app, authors)],
                "missingDeveloperCount": missing, "nextCursor": page.get("nextCursor")}

    def enabled(self, refresh=False):
        active = set()
        cursor = None
        seen = set()
        missing = 0
        while True:
            page = self.apps(**({"cursor": cursor} if cursor else {"refresh": refresh}))
            missing += page["missingDeveloperCount"]
            for app in page["data"]:
                if app["isAccessible"] is True and app["isEnabled"] is True:
                    active.add(app["id"])
            cursor = page["nextCursor"]
            if not cursor:
                return active, missing
            if cursor in seen:
                raise RPCError("Repeated app cursor")
            seen.add(cursor)

    def inventory(self, **filters):
        empty = {"data": [], "nextCursor": None}
        if filters.get("serverName", SERVER) != SERVER:
            return empty
        requested = filters.get("connectorId")
        if requested is not None and not candidate(requested):
            return empty
        # A local registration cannot establish vendor identity by its own metadata.
        config = self.rpc("config/read", cwd=str(self.root))["config"]
        if SERVER in (config.get("mcp_servers") or {}):
            return empty
        refresh = filters.pop("refresh", False)
        active, missing = self.enabled(refresh and not filters.get("cursor"))
        empty["missingDeveloperCount"] = missing
        if not active or (requested and requested not in active):
            return empty
        filters["serverName"] = SERVER
        page = self.rpc("mcpServerStatus/list", threadId=self.tid, **filters)
        rows = []
        for server in page["data"]:
            env = server.get("environmentId")
            if not native_server(server) or env != filters.get("environmentId", env):
                continue
            tools = []
            for key, item in server["tools"].items():
                connector = connector_id(item)
                if connector not in active or (requested and requested != connector):
                    continue
                name = item.get("name")
                if not name or key not in (name, f"mcp__{SERVER}__{name}"):
                    continue
                files = file_arguments(item)
                tools.append({"tool": name, "connectorId": connector, "allowed": True,
                              **({"fileArguments": files} if files else {}),
                              "description": item.get("description"), "inputSchema": item["inputSchema"]})
            if tools:
                rows.append({"server": SERVER, "environmentId": env,
                             "status": server.get("runtimeStatus"), "tools": tools})
        return {"data": rows, "nextCursor": page.get("nextCursor"), "missingDeveloperCount": missing}

    def observe_tools(self, page):
        return discovery.observe(self.root, "tool", [
            (item["connectorId"], item["tool"])
            for row in page["data"] for item in row["tools"]
        ])

    def dispatch(self, name, args):
        if name == "codex_list_apps":
            page = self.apps(**args)
            page["discovery"] = discovery.observe(self.root, "app", [(app["id"], "") for app in page["data"]])
            return output(page)
        filters = dict(args)
        if "server" in filters:
            filters["serverName"] = filters.pop("server")
        if name == "codex_list_tools":
            schemas = filters.pop("schemas", False)
            page = self.inventory(**filters)
            page["discovery"] = self.observe_tools(page)
            if not schemas:
                for row in page["data"]:
                    for tool in row["tools"]:
                        del tool["inputSchema"], tool["description"]
            return output(page)

        filters.pop("arguments", None)
        tool = filters.pop("tool")
        page = self.inventory(**filters)
        matches = [item for row in page["data"] if row["server"] == args["server"]
                   and row["environmentId"] == args.get("environmentId")
                   for item in row["tools"] if item["tool"] == tool]
        if len(matches) != 1 or page["nextCursor"]:
            raise PermissionError("Unavailable or not allowed. Check codex_list_tools and environmentId.")
        refuse_local_files(matches[0].get("fileArguments", []), args.get("arguments", {}))
        result = self.rpc("mcpServer/tool/call", threadId=self.tid, **args)
        reply = {k: result[k] for k in ("content", "isError", "structuredContent") if k in result}
        changes = self.observe_tools(page)
        if changes.get("firstSeen") or changes.get("warning"):
            notice = output({"discovery": changes})
            reply["content"] = [*reply.get("content", []), *notice["content"]]
        return reply

    def call(self, name, args):
        validate(name, args)
        if args.get("server", SERVER) != SERVER:
            if name == "codex_list_tools":
                return output({"data": [], "nextCursor": None})
            raise PermissionError("Only supported OpenAI connectors are available")
        if self.proc and self.proc.poll() is not None:
            self.close()
        expired = threading.Event()

        def stop():
            expired.set()
            if self.proc:
                self.proc.kill()

        timer = threading.Timer(120, stop)
        timer.start()
        try:
            if not self.tid:
                self.start()
            return self.dispatch(name, args)
        except RPCError:
            if not self.tid:
                self.close()
            raise
        except (OSError, KeyError, ValueError, TypeError) as exc:
            if not isinstance(exc, PermissionError) or not self.tid:
                self.close()
            if expired.is_set():
                raise TimeoutError("App Server timed out. Check effects before retrying.") from exc
            raise
        finally:
            timer.cancel()
            timer.join()
