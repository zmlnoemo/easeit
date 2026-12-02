#!/usr/bin/env python3
"""Minimal Figma MCP client over streamable HTTP (stdio-free).

Usage:
  python3 figma_mcp.py <tool> [json-args]

Keeps a session id across calls in a temp file so the server keeps state.
"""
import json
import os
import sys
import urllib.error
import urllib.request

AUTH_FILE = os.path.expanduser("~/.cursor/mcp-figma-auth.json")
SESSION_FILE = os.path.expanduser("~/.cache/figma_mcp_session.json")
URL = "https://mcp.figma.com/mcp"


def _token():
    with open(AUTH_FILE) as f:
        return json.load(f)["_oauth"]["access_token"]


def _post(payload, session_id=None):
    headers = {
        "Authorization": "Bearer " + _token(),
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": "2025-06-18",
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    req = urllib.request.Request(URL, data=json.dumps(payload).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=180) as r:
        sid = r.headers.get("Mcp-Session-Id") or session_id
        body = r.read().decode()
    # parse SSE frames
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
    return sid, out[-1] if out else {"_raw": body}


def _session():
    if os.path.exists(SESSION_FILE):
        try:
            with open(SESSION_FILE) as f:
                return json.load(f).get("sid")
        except Exception:
            return None
    return None


def _save_session(sid):
    if not sid:
        return
    os.makedirs(os.path.dirname(SESSION_FILE), exist_ok=True)
    with open(SESSION_FILE, "w") as f:
        json.dump({"sid": sid}, f)


def initialize():
    sid = _session()
    if sid:
        return sid
    sid, res = _post({
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "easeit-figma-client", "version": "1.0"},
        },
    })
    _save_session(sid)
    # notifications/initialized
    try:
        _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    except Exception:
        pass
    return sid


def call(tool, args):
    sid = initialize()
    if not sid:
        sid, _ = _post({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "easeit-figma-client", "version": "1.0"},
            },
        })
        _save_session(sid)
        _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    sid2, res = _post({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": tool, "arguments": args},
    }, sid)
    if sid2:
        _save_session(sid2)
    return res


def list_tools():
    sid = initialize()
    _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    _s, res = _post({"jsonrpc": "2.0", "id": 3, "method": "tools/list"}, sid)
    return res


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: figma_mcp.py <tool> [json-args]", file=sys.stderr)
        sys.exit(2)
    tool = sys.argv[1]
    args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    if tool == "--list":
        out = list_tools()
    else:
        out = call(tool, args)
    print(json.dumps(out, ensure_ascii=False, indent=2))
