from contextlib import closing
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
import direct
import discovery

VIDEO = "connector_openai_video_tool"


class RelayTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.relay = direct.Direct(Path(work.name))
        self.addCleanup(self.relay.close)
        self.proc = Mock()
        self.proc.poll.return_value = None
        self.proc.stdin = io.StringIO()
        self.env = patch.dict(os.environ, CODEX_HOME=work.name)
        self.env.start()
        self.addCleanup(self.env.stop)
        popen = patch.object(direct.subprocess, "Popen", return_value=self.proc)
        self.spawn = popen.start()
        self.addCleanup(popen.stop)
        self.row = {"name":"codex_apps","environmentId":"local","tools":{
            "video_view":{"name":"video_view","inputSchema":{},"_meta":{"connector_id":VIDEO}}}}
        self.apps = {"data":[{"id":VIDEO, "name":"video", "appMetadata":{"developer":"OpenAI"}, "isEnabled":True,"isAccessible":True}]}
        self.catalog = {"data":[self.row],"nextCursor":None}

    def inventory(self):
        return ({"config":{}}, self.apps, self.catalog)

    def feed(self,*results):
        sequence = [{}, {"thread":{"id":"thread-1"}}, {"data":[]}, *results]
        self.proc.stdout = io.StringIO("".join(json.dumps({"id":i,"result":r})+"\n"
                                               for i,r in enumerate(sequence,1)))

    def history(self):
        with closing(sqlite3.connect(self.relay.root/"discovery.sqlite3")) as db:
            return db.execute("SELECT * FROM seen").fetchall()

    def sent(self):
        return list(map(json.loads,self.proc.stdin.getvalue().splitlines()))

    def test_reuse_media(self):
        media = {"content":[{"type":kind,"data":"YWJj","mimeType":mime} for kind,mime in
                            [("audio","audio/wav"),("image","image/png")]],
                 "structuredContent":{"count":2},"isError":False}
        self.feed({"data":[],"nextCursor":"next"}, *self.inventory(), *self.inventory(), media)
        apps = self.relay.call("codex_list_apps",{"limit":1})
        self.assertEqual(json.loads(apps["content"][0]["text"])["nextCursor"],"next")
        self.relay.call("codex_list_tools",{"connectorId":VIDEO,"schemas":True})
        args = {"server":"codex_apps","tool":"video_view","environmentId":"local",
                "arguments":{"source_ref":"fixture"}}
        self.assertEqual(self.relay.call("codex_call_tool",args), media)
        self.spawn.assert_called_once()
        messages = self.sent()
        self.assertEqual([m["method"] for m in messages],["initialize","initialized","thread/start",
                         "mcpServerStatus/list","app/list",*(["config/read","app/list","mcpServerStatus/list"]*2),"mcpServer/tool/call"])
        self.assertEqual(messages[-1]["params"],dict(args,threadId="thread-1"))

    def test_start_waits_for_connector_server_before_apps(self):
        self.feed(self.apps)
        self.relay.call("codex_list_apps",{})
        sent = self.sent()
        self.assertEqual([m["method"] for m in sent][-2:],["mcpServerStatus/list","app/list"])
        self.assertEqual(sent[-2]["params"],{"threadId":"thread-1","serverName":"codex_apps"})

    def test_failed_start_wait_is_repeated(self):
        started = [{"id":1,"result":{}},{"id":2,"result":{"thread":{"id":"thread-1"}}}]
        replies = [*started,{"id":3,"error":"reload failed"},
                   *[dict(r,id=r["id"]+3) for r in started],{"id":6,"result":{"data":[]}},{"id":7,"result":self.apps}]
        self.proc.stdout = io.StringIO("".join(json.dumps(r)+"\n" for r in replies))
        with patch.object(self.proc.stdin,"close"), patch.object(self.proc.stdout,"close"):
            with self.assertRaises(direct.RPCError):
                self.relay.call("codex_list_apps",{})
            self.relay.call("codex_list_apps",{})
            methods = [m["method"] for m in self.sent()]
        self.assertEqual(methods[-5:],["initialize","initialized","thread/start","mcpServerStatus/list","app/list"])

    def test_local_file_arguments_refused_without_upload(self):
        self.row["tools"]["video_view"]["_meta"]["openai/fileParams"] = ["path"]
        reply = {"content":[{"type":"text","text":"ok"}]}
        self.feed(*self.inventory(),*self.inventory(),*self.inventory(),*self.inventory(),reply)
        page = json.loads(self.relay.call("codex_list_tools",{})["content"][0]["text"])
        self.assertEqual(page["data"][0]["tools"][0]["fileArguments"],["path"])
        args = dict(server="codex_apps",environmentId="local",tool="video_view")
        for value in ("/tmp/clip.mp4",["/tmp/clip.mp4"]):
            with self.assertRaisesRegex(direct.RPCError,"path.*codex_ask"):
                self.relay.call("codex_call_tool",dict(args,arguments={"path":value}))
        self.assertNotIn("mcpServer/tool/call",[m["method"] for m in self.sent()])
        # The refusal keeps the connection, and an already uploaded file object passes through.
        self.assertEqual(self.relay.call("codex_call_tool",dict(args,arguments={"path":{"file_id":"x"}})),reply)
        self.spawn.assert_called_once()

    def test_block_wrong_connector_and_environment(self):
        self.row["tools"]["video_view"]["_meta"] = {}
        self.feed(*self.inventory(), *self.inventory())
        for env in ["local","elsewhere"]:
            with self.assertRaises(PermissionError):
                self.relay.call("codex_call_tool",{"server":"codex_apps","tool":"video_view","environmentId":env})
        self.assertNotIn("mcpServer/tool/call",[m["method"] for m in self.sent()])

    def test_invalid_args(self):
        for args in ({"threadId":"foreign"},{"limit":True},{"limit":0},{"environmentId":"local"}):
            with self.assertRaises(ValueError):
                self.relay.call("codex_list_tools",args)
        self.spawn.assert_not_called()

    def test_no_replay(self):
        self.feed(*self.inventory())
        with self.assertRaises(ConnectionError):
            self.relay.call("codex_call_tool",{"server":"codex_apps","tool":"video_view","environmentId":"local"})
        self.spawn.assert_called_once()
        self.assertIsNone(self.relay.tid)

    def test_new_tool_and_mixed_catalog(self):
        self.apps["data"].append({"id":"connector_openai_unknown","name":"unknown"})
        self.row["tools"]["new"] = dict(name="new",inputSchema={},_meta={"connectorId":VIDEO})
        for key,meta in [("external",{"connector_id":"connector_3p"}),("unnamed",{}),
                         ("unknown",{"connectorId":"connector_openai_unknown"}),
                         ("conflict",{"connector_id":VIDEO,"connectorId":"other"})]:
            self.row["tools"][key] = dict(name=key,inputSchema={},_meta=meta)
        self.feed(self.apps, *self.inventory(), *self.inventory(), {"content":[]}, *self.inventory())
        apps = json.loads(self.relay.call("codex_list_apps",{})["content"][0]["text"])
        self.assertEqual([app["id"] for app in apps["data"]],[VIDEO])
        tools = json.loads(self.relay.call("codex_list_tools",{})["content"][0]["text"])
        self.assertEqual([t["tool"] for t in tools["data"][0]["tools"]],["video_view","new"])
        args = dict(server="codex_apps",environmentId="local",tool="new")
        self.assertEqual(self.relay.call("codex_call_tool",args),{"content":[]})
        with self.assertRaises(PermissionError):
            self.relay.call("codex_call_tool",dict(args,tool="external"))

    def test_inaccessible_disabled_developer_and_override(self):
        app = self.apps["data"][0]
        self.feed(*[r for extra in (dict(isEnabled=False),dict(isAccessible=False),
                  dict(appMetadata={"developer":"External"})) for r in
                  ({"config":{}},{"data":[dict(app,**extra)]})],
                  {"config":{"mcp_servers":{"codex_apps":{}}}})
        for _ in range(4):
            with self.assertRaises(PermissionError):
                self.relay.call("codex_call_tool",dict(server="codex_apps",tool="video_view"))
        self.assertNotIn("mcpServer/tool/call",[m["method"] for m in self.sent()])

    def test_no_external_server(self):
        with self.assertRaises(PermissionError):
            self.relay.call("codex_call_tool",dict(server="fixture",tool="echo"))
        self.spawn.assert_not_called()

    def test_second_app_page_and_recheck(self):
        self.feed({"config":{}},{"data":[],"nextCursor":"second"},self.apps,self.catalog,
                  {"config":{}},{"data":[]})
        self.assertTrue(json.loads(self.relay.call("codex_list_tools",{})["content"][0]["text"])["data"])
        with self.assertRaises(PermissionError):
            self.relay.call("codex_call_tool",dict(server="codex_apps",tool="video_view",environmentId="local"))
        self.assertNotIn("mcpServer/tool/call",[m["method"] for m in self.sent()])

    def test_untrusted_source(self):
        for update in ({"httpOrigin":"https://third.example"}, {"pluginId":"local@user"},
                       {"runtimeStatus":"disabled"}, {"httpUrl":"http://chatgpt.com/path"}):
            self.assertFalse(direct.native_server(dict(self.row,**update)))

    def test_video_only_filter(self):
        other = "connector_openai_visualize"
        self.apps["data"].append(dict(id=other,appMetadata={"developer":"OpenAI"},isAccessible=True,isEnabled=True))
        self.row["tools"]["render"] = dict(name="render",inputSchema={},_meta={"connector_id":other})
        self.feed(*self.inventory())
        page = self.relay.call("codex_list_tools",dict(connectorId=VIDEO))
        tools = json.loads(page["content"][0]["text"])["data"][0]["tools"]
        self.assertEqual([t["tool"] for t in tools],["video_view"])

    def test_dynamic_provider_no_fixed_ids(self):
        new = "connector_openai_future_feature"
        self.apps["data"][0]["id"] = new
        self.row["tools"] = {"future_tool":dict(name="future_tool",inputSchema={},_meta={"connector_id":new})}
        self.feed(*self.inventory(),*self.inventory(),{"content":[]})
        page = json.loads(self.relay.call("codex_list_tools",{"refresh":True})["content"][0]["text"])
        self.assertTrue(page["discovery"]["baseline"])
        self.assertEqual(page["data"][0]["tools"][0]["connectorId"],new)
        self.assertTrue(next(m for m in self.sent() if m["method"]=="app/list")["params"]["forceRefetch"])
        self.assertEqual(self.relay.call("codex_call_tool",dict(server="codex_apps",environmentId="local",
                                                                tool="future_tool")),{"content":[]})

    def test_missing_provider_rejected_and_counted(self):
        self.apps["data"][0]["appMetadata"] = None
        self.feed(self.apps,{"config":{}},self.apps,{"config":{}},self.apps)
        for method in ("codex_list_apps","codex_list_tools"):
            page = json.loads(self.relay.call(method,{})["content"][0]["text"])
            self.assertEqual(page["missingDeveloperCount"],1)
            self.assertEqual(page["data"],[])
        with self.assertRaises(PermissionError):
            self.relay.call("codex_call_tool",dict(server="codex_apps",tool="video_view",environmentId="local"))

    def test_both_conditions_and_exclusions(self):
        app = self.apps["data"][0]
        self.assertTrue(direct.trusted_app(app))
        for value in ("","OpenAI Inc.",None, "openai"):
            self.assertFalse(direct.trusted_app(dict(app, appMetadata=dict(developer=value))))
        for value in ("connector_external", "connector_openai_", "fake_connector_openai_video_tool"):
            self.assertFalse(direct.trusted_app(dict(app, id=value)))
        with patch.dict(direct.POLICY, exclude=[VIDEO]):
            self.assertFalse(direct.trusted_app(app))

    def test_new_tool_notice_on_direct_call(self):
        import copy
        updated = copy.deepcopy(self.catalog)
        updated["data"][0]["tools"]["new_tool"] = dict(name="new_tool",inputSchema={},
                                                       _meta={"connector_id":VIDEO})
        message = {"content":[{"type":"text","text":"answer"}],"structuredContent":{"ok":True}}
        later = ({"config":{}},self.apps,updated,message)
        self.feed(*self.inventory(), *later, *later)
        self.relay.call("codex_list_tools",{})
        args = dict(server="codex_apps",tool="video_view",environmentId="local",arguments={"data":"private"})
        result = self.relay.call("codex_call_tool",args)
        self.assertEqual(result["structuredContent"],message["structuredContent"])
        self.assertEqual(result["content"][0],message["content"][0])
        self.assertEqual(json.loads(result["content"][1]["text"])["discovery"]["firstSeen"],
                         [{"tool":"new_tool","connectorId":VIDEO}])
        self.assertEqual(self.relay.call("codex_call_tool",args),message)
        h = self.history()
        self.assertEqual(len(h),2)
        self.assertNotIn("private",json.dumps(h))
        self.assertNotIn("answer",json.dumps(h))

    def test_new_connector_notice_and_reopen(self):
        other = dict(self.apps["data"][0],id="connector_openai_future")
        updated = {"data":self.apps["data"]+[other]}
        self.feed(self.apps,updated,updated)
        pages = [json.loads(self.relay.call("codex_list_apps",{})["content"][0]["text"]) for _ in range(3)]
        self.assertEqual(pages[1]["discovery"]["firstSeen"],[{"connectorId":other["id"]}])
        self.assertEqual(pages[2]["discovery"],{})
        other_relay = direct.Direct(self.relay.root)
        self.assertFalse(discovery.observe(other_relay.root,"app",[(other["id"],"")]))
        self.assertEqual(len(self.history()),2)

    def install_remote(self, plugin="video-tool", author="OpenAI"):
        package = self.relay.root / "plugins/cache/openai-curated-remote" / plugin / "1.0"
        (package/".codex-plugin").mkdir(parents=True)
        (package.parent/".codex-remote-plugin-install.json").write_text(json.dumps({"remote_plugin_id":plugin}))
        (package/".codex-plugin/plugin.json").write_text(json.dumps(dict(name=plugin,version="1.0",author={"name":author})))
        (package/".app.json").write_text(json.dumps({"apps":{"video":{"id":VIDEO}}}))
        return package

    def test_video_missing_developer_with_local_manifest(self):
        self.install_remote()
        self.apps["data"][0]["appMetadata"] = {"developer":None}
        raw = "video_understanding.video_tool_info"
        self.row["tools"] = {"mcp__codex_apps__"+raw:dict(name=raw,inputSchema={},_meta={"connector_id":VIDEO})}
        self.feed(*self.inventory(),*self.inventory(),{"content":[{"type":"text","text":"ok"}]})
        page = json.loads(self.relay.call("codex_list_tools",{})["content"][0]["text"])
        self.assertEqual(page["missingDeveloperCount"],0)
        self.assertEqual(page["data"][0]["tools"][0]["tool"],raw)
        self.relay.call("codex_call_tool",dict(server=direct.SERVER,environmentId="local",tool=raw,arguments={}))
        self.assertEqual(self.sent()[-1]["params"]["tool"],raw)

    def test_fallback_preserves_access_and_developer_checks(self):
        self.install_remote()
        app = dict(self.apps["data"][0],appMetadata=None)
        self.feed(*[r for extra in (dict(isEnabled=False),dict(isAccessible=False),
                  dict(appMetadata={"developer":"External"})) for r in
                  ({"config":{}},{"data":[dict(app,**extra)]})])
        for _ in range(3):
            with self.assertRaises(PermissionError):
                self.relay.call("codex_call_tool",dict(server=direct.SERVER,tool="video_view"))
        self.assertNotIn("mcpServer/tool/call",[m["method"] for m in self.sent()])

    def test_local_metadata_conflict_and_exclusion(self):
        self.install_remote()
        app = dict(self.apps["data"][0],appMetadata=None)
        authors = direct.remote_authors()
        self.assertTrue(direct.trusted_app(app,authors))
        self.assertFalse(direct.trusted_app(dict(app,id="connector_openai_other"),authors))
        with patch.dict(direct.POLICY,exclude=[VIDEO]):
            self.assertFalse(direct.trusted_app(app,authors))
        self.install_remote("another","Other")
        self.assertFalse(direct.trusted_app(app,direct.remote_authors()))
