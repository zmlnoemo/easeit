#!/usr/bin/env python3
"""Refresh-scoped Figma MCP client: refreshes the OAuth token before every call.

Usage: python3 figma_mcp_live.py <tool> [json-args]
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

AUTH_FILE = os.path.expanduser("~/.cursor/mcp-figma-auth.json")
URL = "https://mcp.figma.com/mcp"


def _fresh_token():
    o = json.load(open(AUTH_FILE))["_oauth"]
    data = urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "refresh_token": o["refresh_token"],
        "client_id": o["client_id"],
        "client_secret": o["client_secret"],
        "scope": "mcp:connect",
    }).encode()
    req = urllib.request.Request(
        o["token_endpoint"], data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["access_token"]


def _post(payload, token, sid=None):
    headers = {
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": "2025-06-18",
    }
    if sid:
        headers["Mcp-Session-Id"] = sid
    req = urllib.request.Request(URL, data=json.dumps(payload).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=180) as r:
        sid2 = r.headers.get("Mcp-Session-Id") or sid
        body = r.read().decode()
    out = []
    for line in body.splitlines():
        if line.startswith("data:"):
            try:
                out.append(json.loads(line[5:].strip()))
            except json.JSONDecodeError:
                pass
    if not out and body.strip():
        try:
            out.append(json.loads(body))
        except json.JSONDecodeError:
            out.append({"_raw": body})
    return sid2, (out[-1] if out else {"_raw": body})


def call(tool, args, token=None):
    token = token or _fresh_token()
    sid, _ = _post({
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                   "clientInfo": {"name": "easeit-live", "version": "1.0"}},
    }, token)
    try:
        _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, token, sid)
    except Exception:
        pass
    _s, res = _post({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": tool, "arguments": args},
    }, token, sid)
    return res


def text_of(res):
    if res.get("result", {}).get("isError"):
        return None, res["result"]["content"][0]["text"]
    return "\n\n===== NEXT =====\n\n".join(
        c["text"] for c in res.get("result", {}).get("content", [])
        if c.get("type") == "text"), None


if __name__ == "__main__":
    tool = sys.argv[1]
    args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    r = call(tool, args)
    if r.get("result", {}).get("isError"):
        print("ISERROR:", r["result"]["content"][0]["text"][:600])
        sys.exit(1)
    print(text_of(r)[0] or "")
