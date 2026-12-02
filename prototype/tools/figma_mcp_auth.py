#!/usr/bin/env python3
"""Figma MCP Server OAuth 认证。

流程：
1. 通过动态客户端注册获取 client_id / client_secret
2. 打开浏览器让用户授权
3. 本地 HTTP 服务接收回调，交换 access_token
4. 凭据保存到 ~/.cursor/mcp-figma-auth.json
"""
import base64
import hashlib
import http.server
import json
import os
import secrets
import socket
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

ISSUER = "https://api.figma.com"
REGISTER = f"{ISSUER}/v1/oauth/mcp/register"
AUTH = "https://www.figma.com/oauth/mcp"
TOKEN = f"{ISSUER}/v1/oauth/token"
SCOPE = "mcp:connect"
OUT = Path.home() / ".cursor" / "mcp-figma-auth.json"


def post_json(url, data, headers=None):
    body = json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main():
    port = free_port()
    redirect = f"http://127.0.0.1:{port}/callback"
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()

    print("[1/4] 注册 OAuth 客户端…")
    reg = post_json(REGISTER, {
        "client_name": "Cursor Figma MCP Client",
        "redirect_uris": [redirect],
        "grant_types": ["authorization_code", "refresh_token"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "client_secret_post",
        "scope": SCOPE,
    })
    client_id = reg.get("client_id")
    client_secret = reg.get("client_secret")
    if not client_id:
        print("注册失败:", reg)
        sys.exit(1)
    print(f"      client_id={client_id}")

    got = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.urlparse(self.path)
            params = urllib.parse.parse_qs(q.query)
            if q.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return
            got.update({k: v[0] for k, v in params.items()})
            html = ("<html><head><meta charset='utf-8'>"
                    "<style>body{font:16px -apple-system;display:flex;height:100vh;"
                    "align-items:center;justify-content:center;background:#F7F9FC;"
                    "color:#042E5A}</style></head><body>"
                    "<div style='text-align:center'>"
                    "<h2>✅ 授权成功</h2><p>可以关闭此页面，回到 Cursor。</p>"
                    "</div></body></html>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    url = (f"{AUTH}?response_type=code&client_id={client_id}"
           f"&redirect_uri={urllib.parse.quote(redirect, safe='')}"
           f"&scope={SCOPE}&state={state}"
           f"&code_challenge={challenge}&code_challenge_method=S256")
    print("\n[2/4] 打开浏览器授权…")
    print(f"      {url}\n")
    webbrowser.open(url)
    print("      等待授权回调（最多 180 秒）…")

    deadline = time.time() + 180
    while time.time() < deadline and "code" not in got:
        time.sleep(0.5)
    srv.shutdown()

    if "code" not in got:
        print("超时，未收到授权码")
        sys.exit(1)
    if got.get("state") != state:
        print("state 校验失败")
        sys.exit(1)

    print("[3/4] 交换 access_token…")
    tok = post_json(TOKEN, {
        "grant_type": "authorization_code",
        "code": got["code"],
        "redirect_uri": redirect,
        "client_id": client_id,
        "client_secret": client_secret,
        "code_verifier": verifier,
    })
    at = tok.get("access_token")
    if not at:
        print("换取 token 失败:", tok)
        sys.exit(1)

    cred = {
        "mcpServers": {
            "figma": {
                "url": "https://mcp.figma.com/mcp",
                "headers": {"Authorization": f"Bearer {at}"},
            }
        },
        "oauth": {
            "access_token": at,
            "refresh_token": tok.get("refresh_token"),
            "expires_in": tok.get("expires_in"),
            "client_id": client_id,
            "client_secret": client_secret,
            "token_endpoint": TOKEN,
            "scope": SCOPE,
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(cred, indent=1), encoding="utf-8")
    os.chmod(OUT, 0o600)

    print("[4/4] 完成 ✓")
    print(f"      凭据已保存: {OUT}")
    print(f"      token 有效期: {tok.get('expires_in')} 秒")
    print("\n下一步：在 Cursor 里运行  cursor --add-mcp '<上面生成的 mcpServers JSON>'")
    print("或手动在 Settings → Tools & MCP 里配置。")


if __name__ == "__main__":
    main()
