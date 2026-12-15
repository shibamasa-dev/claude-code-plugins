import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "server"))
import agent
import bridge
import direct
from direct import RPCError


class StubAgent(agent.Agent):
    """Simulate notifications, preserving which JSON-RPC methods were requested."""
    def __init__(self, root):
        super().__init__(root)
        self.requests = []
        self.saved = {}
        self.counter = 0

    def connect(self):
        self.proc = self

    def poll(self):
        return None

    def close(self):
        self.proc = None
        super().close()

    def rpc(self, method, *, events=None, **params):
        self.requests.append((method,params))
        if method == "thread/start":
            self.counter += 1
            return {"thread":{"id":str(self.counter), "ephemeral":params["ephemeral"]}}
        tid = params["threadId"]
        if method in ("thread/read", "thread/resume"):
            if tid not in self.saved:
                raise RPCError("not found")
            return {"thread": self.saved[tid]}
        assert method == "turn/start"
        self.current = tid
        if tid in self.saved or self.requests[-2][0]=="thread/start" and not self.requests[-2][1]["ephemeral"]:
            self.saved[tid] = dict(id=tid,cwd=params["cwd"],status={"type":"idle"},ephemeral=False)
        events.append({"method":"item/completed","params":{"threadId":tid,"turnId":"now",
                      "item":{"type":"agentMessage","text":"answer-"+tid}}})
        return {"turn":{"id":"now"}}

    def messages(self):
        for tid, turn in [("other","now"),(self.current,"old")]:
            yield {"method":"item/completed","params":{"threadId":tid, "turnId":turn,
                   "item":{"type":"agentMessage","text":"wrong"}}}
        yield {"method":"turn/completed","params":{"threadId":self.current,
               "turn":{"id":"now","status":"completed"}}}


class Tests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.agent = StubAgent(self.root)
        temp = patch.object(tempfile,"tempdir",str(self.root))
        temp.start()
        self.addCleanup(temp.stop)

    def ask(self, **kwargs):
        return self.agent.ask({"prompt":"test",**kwargs})

    def test_mcp(self):
        msgs=[dict(id=1,method="initialize",params=dict(protocolVersion="2025-06-18")),
              dict(method="notifications/initialized"),dict(id=2,method="tools/list"),
              dict(id=3,method="tools/call",params=dict(name="bad"))]
        out=subprocess.check_output([sys.executable,str(BASE/"server/bridge.py")],text=True,input="".join(json.dumps(m)+"\n" for m in msgs))
        a,b,c=map(json.loads,out.splitlines())
        self.assertEqual(a["result"]["protocolVersion"],"2025-06-18")
        version = json.loads((BASE/".claude-plugin/plugin.json").read_text())["version"]
        self.assertEqual(a["result"]["serverInfo"],{"name":"codex-bridge","version":version})
        self.assertIn("fileArguments",a["result"]["instructions"])
        self.assertEqual({t["name"] for t in b["result"]["tools"]},
                         {"codex_list_apps","codex_list_tools","codex_call_tool","codex_ask"})
        self.assertTrue(c["result"]["isError"])

    def test_json_rpc_error_codes(self):
        lines = ['{"id":1,', '{"id":2}', '{"id":3,"method":"nope"}', '{"id":4,"method":"ping"}']
        out = subprocess.check_output([sys.executable,str(BASE/"server/bridge.py")],text=True,input="\n".join(lines)+"\n")
        replies = list(map(json.loads,out.splitlines()))
        self.assertEqual([(r["id"],r.get("error",{}).get("code")) for r in replies],
                         [(None,-32700),(2,-32600),(3,-32601),(4,None)])

    def test_structured(self):
        with patch.object(bridge,"AGENT",self.agent):
            r=bridge.handle(dict(method="tools/call",params=dict(name="codex_ask",arguments=dict(prompt="test"))))
        self.assertEqual(json.loads(r["content"][0]["text"]),r["structuredContent"])
        self.assertEqual(r["structuredContent"]["response"],"answer-1")

    def test_new_and_followup(self):
        a = self.ask()
        b = self.ask(cwd="temp")
        self.assertNotEqual(a["thread_id"],b["thread_id"])
        self.assertNotEqual(a["cwd"],b["cwd"])
        self.assertTrue(Path(a["cwd"]).is_dir())
        self.assertFalse(a["ephemeral"])
        self.assertEqual(self.ask(thread_id=a["thread_id"]),a)
        self.assertEqual([m for m,_ in self.agent.requests],["thread/start","turn/start"]*2+["turn/start"])

    def test_restart(self):
        a = self.ask(cwd=str(self.root))
        self.agent.close()
        self.assertEqual(self.ask(thread_id=a["thread_id"]),a)
        self.assertEqual([m for m,_ in self.agent.requests][-3:],["thread/read","thread/resume","turn/start"])

    def test_ephemeral(self):
        a = self.ask(ephemeral=True)
        self.assertEqual(self.ask(thread_id=a["thread_id"]),a)
        with self.assertRaises(ValueError):
            self.ask(thread_id=a["thread_id"],ephemeral=False)
        self.agent.close()
        with self.assertRaises(RPCError):
            self.ask(thread_id=a["thread_id"])
        self.assertEqual(self.agent.requests[-1][0],"thread/read")

    def test_missing_and_change(self):
        a = self.ask()
        Path(a["cwd"]).rmdir()
        with self.assertRaises(ValueError):
            self.ask(thread_id=a["thread_id"])
        b = self.ask(thread_id=a["thread_id"],cwd=str(self.root))
        self.assertEqual(b["cwd"],str(self.root))
        c = self.ask(thread_id=b["thread_id"],cwd="temp")
        self.assertNotEqual(c["cwd"],b["cwd"])
        self.assertEqual(c,self.ask(thread_id=b["thread_id"]))

    def test_options(self):
        a = self.ask(model="demo",reasoning_effort="high",sandbox="workspace-write")
        p = self.agent.requests[-1][1]
        self.assertEqual((p["model"],p["effort"],p["sandboxPolicy"]["type"]),("demo","high","workspaceWrite"))
        self.ask(thread_id=a["thread_id"])
        self.assertEqual(self.agent.requests[-1][1]["sandboxPolicy"]["type"],"readOnly")

    def test_write_access_stays_on_the_turn(self):
        tid = self.ask(sandbox="workspace-write")["thread_id"]
        self.agent.close()
        self.ask(thread_id=tid,sandbox="workspace-write")
        opened = [p["sandbox"] for m,p in self.agent.requests if m in ("thread/start","thread/resume")]
        self.assertEqual(opened,["read-only","read-only"])
        self.assertEqual(self.agent.requests[-1][1]["sandboxPolicy"]["type"],"workspaceWrite")

    def test_reject(self):
        for args in [{"sandbox":"danger-full-access"},{"cwd":"."},{"cwd":str(self.root/"missing")},
                     {"ephemeral":"true"},{"thread_id":""},{"skills":["invalid"]}]:
            with self.assertRaises(ValueError):
                self.ask(**args)
        self.assertEqual(self.agent.requests,[])

    def test_default_model_applies_to_new_threads_only(self):
        with patch.dict(os.environ, CODEX_BRIDGE_MODEL="from-config"):
            a = self.ask()
            self.assertEqual(self.agent.requests[0][1]["model"],"from-config")
            self.agent.close()
            self.ask(thread_id=a["thread_id"])
            self.assertNotIn("model",self.agent.requests[-2][1])
        with patch.dict(os.environ, CODEX_BRIDGE_MODEL=""):
            self.ask()
            self.assertNotIn("model",self.agent.requests[-2][1])

    def test_missing_codex_is_explained(self):
        with patch.dict(os.environ, CODEX_BRIDGE_CODEX_PATH=str(self.root/"no-codex")):
            for call in (lambda: agent.Agent(self.root).ask({"prompt":"x"}),
                         lambda: direct.Direct(self.root).call("codex_list_apps",{})):
                with self.assertRaisesRegex(FileNotFoundError,"no-codex.*codex_path"):
                    call()

    def test_mcp_config_leaves_the_data_directory_to_claude_code(self):
        # "CLAUDE_PLUGIN_DATA": "${CLAUDE_PLUGIN_DATA}" reaches the server unexpanded and creates a folder of that name.
        server = json.loads((BASE/".mcp.json").read_text())["mcpServers"]["codex"]
        self.assertNotIn("CLAUDE_PLUGIN_DATA",server["env"])
        options = json.loads((BASE/".claude-plugin/plugin.json").read_text())["userConfig"]
        self.assertEqual(server["env"],{"CODEX_BRIDGE_"+k.upper(): "${user_config.%s}" % k for k in options})

    def test_exclude_connectors_option(self):
        code = "import sys; sys.path.insert(0,sys.argv[1]); import direct; print(direct.POLICY['exclude'])"
        for value, want in (("connector_openai_a, connector_openai_b",["connector_openai_a","connector_openai_b"]),("",[])):
            env = dict(os.environ, CODEX_BRIDGE_EXCLUDE_CONNECTORS=value)
            out = subprocess.check_output([sys.executable,"-c",code,str(BASE/"server")],text=True,env=env)
            self.assertEqual(out.strip(),str(want))

    def test_data_directory(self):
        code = "import sys; sys.path.insert(0,sys.argv[1]); import bridge; print(bridge.ROOT)"
        for data, want in ((str(self.root), self.root), ("", self.root/".claude/state/codex-bridge")):
            env = dict(os.environ, HOME=str(self.root), CLAUDE_PLUGIN_DATA=data)
            out = subprocess.check_output([sys.executable,"-c",code,str(BASE/"server")],text=True,env=env)
            self.assertEqual(Path(out.strip()),want)
