"""Minimal local-only fixture, no model or network."""
import json
import sys

for line in sys.stdin:
    r = json.loads(line)
    if "id" not in r:
        continue
    method = r["method"]
    result = {}
    if method == "initialize":
        result = {"protocolVersion":r["params"]["protocolVersion"],"capabilities":{"tools":{}},
                  "serverInfo":{"name":"test-echo","version":"1"}}
    elif method == "tools/list":
        result = {"tools":[{"name":"echo","description":"Local echo","inputSchema":{"type":"object",
                          "properties":{"value":{"type":"string"}}}}]}
    elif method == "tools/call":
        result = {"content":[{"type":"text","text":r["params"]["arguments"]["value"]}]}
    print(json.dumps({"jsonrpc":"2.0","id":r["id"],"result":result}),flush=True)
