"""stdio MCP server of the codex-bridge plugin: GPT turns (codex_ask) and direct tool calls, on separate connections.

Settings come from the environment, which .mcp.json fills from userConfig. Standard library only.
"""
import atexit
import json
import os
from pathlib import Path
import sys

import agent
import direct

ROOT = Path(os.environ.get("CLAUDE_PLUGIN_DATA") or Path.home() / ".claude/state/codex-bridge").resolve()
INSTRUCTIONS = (
    "codex_ask hands work to GPT and returns its words. codex_call_tool runs an OpenAI tool itself and returns the raw "
    "result, such as images you can look at. When the user wants a local file inspected (for example a video), look at it "
    "yourself: find the tools with codex_list_tools, have codex_ask only call the tool that takes the file "
    "(fileArguments) and return its JSON, then fetch the content with codex_call_tool. Leave the whole job to "
    "codex_ask when the user wants GPT's opinion or work."
)
DIRECT = direct.Direct(ROOT / "direct")
AGENT = agent.Agent(ROOT / "agent")
atexit.register(DIRECT.close)
atexit.register(AGENT.close)


def handle(m):
    method = m["method"]
    if method=="initialize":
        version=m["params"]["protocolVersion"]
        return {"protocolVersion":version if version in ("2024-11-05","2025-03-26","2025-06-18","2025-11-25") else "2025-11-25",
                "capabilities":{"tools":{}},"instructions":INSTRUCTIONS,"serverInfo":{"name":"codex-bridge","version":direct.VERSION}}
    if method=="ping":
        return {}
    if method=="tools/list":
        return {"tools":direct.TOOLS + [agent.TOOL]}
    if method=="tools/call":
        try:
            p=m["params"]
            if p["name"] in direct.SPECS:
                return DIRECT.call(p["name"],p.get("arguments",{}))
            if p["name"] != "codex_ask":
                raise ValueError("Unknown tool")
            result = AGENT.ask(p.get("arguments", {}))
            return {**direct.output(result), "structuredContent": result}
        except Exception as exc:
            return {"isError":True,"content":[{"type":"text","text":str(exc)}]}
    raise NotImplementedError("Unknown method: " + str(method))


if __name__=="__main__":
    for line in sys.stdin:
        response={"jsonrpc":"2.0","id":None}
        try:
            request=json.loads(line)
            if "id" not in request:
                continue
            response["id"]=request["id"]
            response["result"]=handle(request)
        except Exception as exc:
            code={json.JSONDecodeError:-32700,NotImplementedError:-32601}.get(type(exc),-32600)
            response["error"]={"code":code,"message":str(exc)}
        print(json.dumps(response),flush=True)
