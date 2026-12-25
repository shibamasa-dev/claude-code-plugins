"""Real CLI persistence check. Start and interrupt a local-only, unauthenticated turn."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from agent import Agent
from direct import RPCError


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        os.environ["CODEX_HOME"] = str(root)
        tempfile.tempdir = str(root)
        (root/"config.toml").write_text("""
model_provider = "test_local"
model = "gpt-5.4"
[model_providers.test_local]
name = "test_local"
base_url = "http://127.0.0.1:1/v1"
wire_api = "responses"
request_max_retries = 0
stream_max_retries = 0
""")
        agent = Agent(root/"work")
        timer = threading.Timer(30, lambda: agent.proc and agent.proc.kill())
        timer.start()
        try:
            agent.connect()
            a = agent.prepare({})
            b = agent.prepare({"ephemeral":True, "cwd":"temp"})
            assert a["thread_id"] != b["thread_id"] and a["cwd"] != b["cwd"]
            assert not a["ephemeral"] and b["ephemeral"]
            print("Distinct new threads and temporary directories OK",flush=True)
            tid = a["thread_id"]
            turn = agent.rpc("turn/start",threadId=tid,input=[{"type":"text","text":"local smoke"}])
            try:
                agent.rpc("turn/interrupt",threadId=tid,turnId=turn["turn"]["id"])
            except RPCError:
                # The intentionally unavailable local endpoint can fail first.
                if agent.rpc("thread/read",threadId=tid)["thread"]["status"]["type"]=="active":
                    raise
            agent.close()
            agent.connect()
            resumed = agent.prepare({"thread_id":tid})
            assert resumed == a, (resumed,a)
            print("Persistent thread and cwd after restart OK")
            agent.close()
            agent.connect()
            repo = root/"repo"  # Codex records trust only for Git repositories
            subprocess.run(["git","init","-q",str(repo)],check=True)
            agent.prepare({"cwd":str(repo),"sandbox":"workspace-write"})
            agent.prepare({"thread_id":tid,"cwd":str(repo),"sandbox":"workspace-write"})
            assert "trust_level" not in (root/"config.toml").read_text()
            print("Write access leaves the folder untrusted OK")
            try:
                agent.prepare({"thread_id":b["thread_id"]})
            except (RPCError,ValueError):
                print("Ephemeral thread unavailable after restart OK")
            else:
                raise AssertionError("Unexpected ephemeral resume")
        finally:
            timer.cancel()
            agent.close()


if __name__ == "__main__":
    main()
