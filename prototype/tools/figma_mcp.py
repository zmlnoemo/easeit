#!/usr/bin/env python3
"""Figma MCP 客户端封装 —— 用 OAuth access_token 直连 mcp.figma.com。

用法:
    python3 tools/figma_mcp.py whoami
    python3 tools/figma_mcp.py screenshot <fileKey> <nodeId>
    python3 tools/figma_mcp.py context <fileKey> <nodeId>
    python3 tools/figma_mcp.py vars <fileKey> <nodeId>
    python3 tools/figma_mcp.py tools
"""
import json
import sys
import urllib.request
import urllib.error
from pathlib import Path

ENDPOINT = "https://mcp.figma.com/mcp"
CRED = Path.home() / ".cursor" / "mcp-figma-auth.json"
PROTO = "2025-06-18"


def token():
    return json.loads(CRED.read_text())["_oauth"]["access_token"]


def rpc(method, params=None, _sid=None, _id=1):
    body = {"jsonrpc": "2.0", "id": _id, "method": method}
    if params is not None:
        body["params"] = params
    hdrs = {
        "Authorization": f"Bearer {token()}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": PROTO,
    }
    if _sid:
        hdrs["mcp-session-id"] = _sid
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(), method="POST")
    for k, v in hdrs.items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=180) as r:
        sid = r.headers.get("mcp-session-id") or _sid
        raw = r.read().decode()
    out = None
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("data:"):
            line = line[5:].strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict) and "result" in d:
            out = d["result"]
        elif isinstance(d, dict) and "error" in d:
            out = {"error": d["error"]}
    return out, sid


class Client:
    def __init__(self):
        _, self.sid = rpc("initialize", {
            "protocolVersion": PROTO,
            "capabilities": {},
            "clientInfo": {"name": "figma_mcp_py", "version": "1.0"},
        })
        rpc("notifications/initialized", _sid=self.sid)

    def call(self, tool, args):
        res, _ = rpc("tools/call", {"name": tool, "arguments": args}, _sid=self.sid, _id=2)
        return res


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    c = Client()
    if cmd == "whoami":
        print(json.dumps(c.call("whoami", {}), indent=1, ensure_ascii=False)[:2000])
    elif cmd == "tools":
        res, _ = rpc("tools/list", {}, _sid=c.sid)
        for t in res.get("tools", []):
            print("-", t["name"])
    elif cmd == "call":
        # 通用调用: python3 tools/figma_mcp.py call <tool> '<json args>'
        tool = sys.argv[2]
        args = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
        print(json.dumps(c.call(tool, args), indent=1, ensure_ascii=False)[:20000])
    elif cmd == "schema":
        # 打印指定工具的 inputSchema: call <tool>
        res, _ = rpc("tools/list", {}, _sid=c.sid)
        for t in res.get("tools", []):
            if t["name"] == sys.argv[2]:
                print(json.dumps(t, indent=1, ensure_ascii=False))
    elif cmd in ("screenshot", "context", "vars", "metadata", "motion"):
        tool = {"screenshot": "get_screenshot", "context": "get_design_context",
                "vars": "get_variable_defs", "metadata": "get_metadata",
                "motion": "get_motion_context"}[cmd]
        fk, nid = sys.argv[2], sys.argv[3]
        args = {"fileKey": fk, "nodeId": nid}
        if tool == "get_variable_defs":
            args["node_id"] = nid
            del args["nodeId"]
        print(json.dumps(c.call(tool, args), indent=1, ensure_ascii=False)[:12000])


if __name__ == "__main__":
    main()
