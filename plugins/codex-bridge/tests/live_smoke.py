"""Exercise the stdio bridge with real Codex, a disposable home and an echo MCP."""
from itertools import count
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parents[1]
SEQ = count(1)


def call(proc, method, params, error=False):
    seq = next(SEQ)
    proc.stdin.write(json.dumps({"jsonrpc":"2.0","id":seq,"method":method,"params":params})+"\n")
    proc.stdin.flush()
    reply = json.loads(proc.stdout.readline())
    assert reply["id"] == seq and bool(reply["result"].get("isError")) == error, reply
    return reply["result"]


def main():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        env = dict(os.environ, CODEX_HOME=temp, CLAUDE_PLUGIN_DATA=str(root/"work"))
        (root/"config.toml").write_text(
            '[mcp_servers.fixture]\ncommand = '+json.dumps(sys.executable)+'\nargs = '+
            json.dumps([str(BASE/"tests/echo_mcp.py")])+'\n')
        with subprocess.Popen([sys.executable, str(BASE/"server/bridge.py")],env=env,stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,text=True) as proc:
            info = call(proc,"initialize",{"protocolVersion":"2025-06-18","capabilities":{},
                                     "clientInfo":{"name":"smoke","version":"1"}})
            print(info["serverInfo"])
            proc.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
            calls = call(proc,"tools/list",{})
            assert len(calls["tools"]) == 4
            result = call(proc,"tools/call",{"name":"codex_list_tools","arguments":{"server":"fixture"}})
            assert json.loads(result["content"][0]["text"])["data"] == []
            call(proc,"tools/call",{"name":"codex_call_tool","arguments":{
                    "server":"fixture","tool":"echo","arguments":{"value":"blocked"}}},error=True)
            print("External MCP hidden and blocked")
        sys.path.insert(0,str(BASE/"server"))
        import direct
        os.environ.update(env)
        client = direct.Direct(root/"work")
        try:
            client.start()
            page = client.rpc("mcpServerStatus/list",threadId=client.tid,serverName="fixture")
            assert any("echo" in s["tools"] for s in page["data"])
            print("Real App Server has fixture.echo")
            for value in ("first","second"):
                answer = client.rpc("mcpServer/tool/call",threadId=client.tid,server="fixture",
                                    tool="echo",arguments={"value":value})
                assert answer["content"][0]["text"] == value
            print("Underlying CLI echo calls OK")
            print("Filtered inventory:",client.call("codex_list_tools",{}))
        finally:
            client.close()


if __name__ == "__main__":
    main()
