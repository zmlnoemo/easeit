#!/usr/bin/env python3
"""CIMD 方式连接 Figma MCP Server（Cursor 内置连接器被端口冲突阻塞时的备用方案）。

原理：MCP 规范 2026-07-28 废弃动态客户端注册（DCR），改用
Client ID Metadata Document（CIMD）——client_id 直接是一个 HTTPS URL。

流程：
1. 本地 HTTP 服务托管 /mcp-client.json（metadata 文档）
2. localtunnel 暴露为公网 HTTPS 域名
3. 打开 Figma 授权页（client_id = 该 HTTPS URL）
4. 本地接收回调 → 交换 access_token
5. 输出可写入 .cursor/mcp.json 的配置

依赖：~/.cursor/mcp-tools/node_modules/.bin/lt（npm i localtunnel）
"""
import base64
import hashlib
import http.server
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

ISSUER = "https://api.figma.com"
TOKEN = f"{ISSUER}/v1/oauth/token"
AUTH = "https://www.figma.com/oauth/mcp"
SCOPE = "mcp:connect"
OUT = Path.home() / ".cursor" / "mcp-figma-auth.json"
LT = Path.home() / ".cursor" / "mcp-tools" / "node_modules" / ".bin" / "lt"
# launchd 环境 PATH 很干净，显式补上 node
NODE_BIN = "/opt/homebrew/bin/node"
if not Path(NODE_BIN).exists():
    for cand in ("/usr/local/bin/node", "/usr/bin/node"):
        if Path(cand).exists():
            NODE_BIN = cand
            break
LT_JS = Path.home() / ".cursor" / "mcp-tools" / "node_modules" / "localtunnel" / "bin" / "lt.js"
LT_CMD = [NODE_BIN, str(LT_JS)] if LT_JS.exists() else [str(LT)]


def post_json(url, data):
    body = json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "Cursor/3.27.22")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def wait_for(url, timeout=25):
    """轮询直到公网地址可返回预期内容。"""
    deadline = time.time() + timeout
    last = ""
    while time.time() < deadline:
        try:
            req = urllib.request.Request(url, headers={"Bypass-Tunnel-Reminder": "true"})
            with urllib.request.urlopen(req, timeout=10) as r:
                body = r.read().decode()
            if "client_id" in body:
                return True, body
            last = body[:80]
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
        time.sleep(1.5)
    return False, last


def main():
    if not LT.exists():
        print(f"缺少 {LT}\n请执行: cd ~/.cursor/mcp-tools && npm install localtunnel", flush=True)
        sys.exit(1)

    cb_port = free_port()
    redirect = f"http://127.0.0.1:{cb_port}/callback"
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()

    got = {}
    metadata_holder = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            path = urllib.parse.urlparse(self.path).path
            if path == "/mcp-client.json":
                body = json.dumps(metadata_holder["doc"]).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/callback":
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                got.update({k: v[0] for k, v in q.items()})
                html = ("<html><head><meta charset='utf-8'>"
                        "<style>body{font:16px -apple-system;display:flex;height:100vh;"
                        "align-items:center;justify-content:center;background:#F7F9FC;"
                        "color:#042E5A}</style></head><body>"
                        "<div style='text-align:center'><h2>✅ 授权成功</h2>"
                        "<p>可以关闭此页面，回到 Cursor。</p></div></body></html>")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(html.encode())
                return
            self.send_response(404)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", cb_port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"[1/5] 本地 metadata 服务已启动 (127.0.0.1:{cb_port})", flush=True)

    print("[2/5] 启动 localtunnel 隧道…", flush=True)
    public = None
    proc = None
    # localtunnel 在 launchd 环境下启动较慢，最多尝试 3 次
    for attempt in range(1, 4):
        proc = subprocess.Popen(
            LT_CMD + ["--port", str(cb_port)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        deadline = time.time() + 60
        while time.time() < deadline and not public:
            line = proc.stdout.readline()
            if not line:
                if proc.poll() is not None:
                    break
                continue
            if "loca.lt" in line:
                for tok in line.split():
                    if "loca.lt" in tok:
                        public = tok.strip().rstrip(".")
                        break
        if public:
            break
        print(f"      第 {attempt} 次尝试失败，重试…", flush=True)
        try:
            proc.terminate()
        except Exception:
            pass
        time.sleep(3)
    if not public:
        if proc:
            proc.terminate()
        print("隧道启动失败", flush=True)
        sys.exit(1)
    print(f"      公网地址: {public}", flush=True)

    metadata_url = f"{public}/mcp-client.json"
    metadata_holder["doc"] = {
        "client_id": metadata_url,
        "client_name": "Cursor Figma MCP Client",
        "client_uri": "https://cursor.com",
        "redirect_uris": [redirect],
        "grant_types": ["authorization_code"],
        "response_types": ["code"],
        "token_endpoint_auth_method": "none",
        "scope": SCOPE,
    }

    print("[3/5] 验证公网可达…", flush=True)
    ok, detail = wait_for(metadata_url)
    if not ok:
        proc.terminate()
        print(f"      公网不可达: {detail}", flush=True)
        sys.exit(1)
    print("      ✓ 公网可读", flush=True)

    print("[4/5] 打开 Figma 授权页…", flush=True)
    url = (f"{AUTH}?response_type=code&client_id={urllib.parse.quote(metadata_url, safe='')}"
           f"&redirect_uri={urllib.parse.quote(redirect, safe='')}"
           f"&scope={SCOPE}&state={state}"
           f"&code_challenge={challenge}&code_challenge_method=S256")
    print(f"      {url}\n", flush=True)
    webbrowser.open(url)
    print("      等待授权回调（最多 300 秒）…", flush=True)

    deadline = time.time() + 300
    while time.time() < deadline and "code" not in got and "error" not in got:
        time.sleep(0.5)
    proc.terminate()
    srv.shutdown()

    if "error" in got:
        print(f"授权失败: {got.get('error')} - {got.get('error_description')}", flush=True)
        sys.exit(1)
    if "code" not in got:
        print("超时，未收到授权码", flush=True)
        sys.exit(1)
    if got.get("state") != state:
        print("state 校验失败", flush=True)
        sys.exit(1)

    print("[5/5] 交换 access_token…", flush=True)
    tok = post_json(TOKEN, {
        "grant_type": "authorization_code",
        "code": got["code"],
        "redirect_uri": redirect,
        "client_id": metadata_url,
        "code_verifier": verifier,
    })
    at = tok.get("access_token")
    if not at:
        print("换取 token 失败:", json.dumps(tok, indent=1), flush=True)
        sys.exit(1)

    cred = {
        "mcpServers": {
            "figma": {
                "url": "https://mcp.figma.com/mcp",
                "headers": {"Authorization": f"Bearer {at}"},
            }
        }
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(cred, indent=1), encoding="utf-8")
    os.chmod(OUT, 0o600)
    print("      ✓ 完成", flush=True)
    print(f"      凭据: {OUT}", flush=True)
    print(f"      token 有效期: {tok.get('expires_in')} 秒", flush=True)
    print(f"\n把以下内容写入 .cursor/mcp.json:\n{json.dumps(cred, indent=1)}", flush=True)


if __name__ == "__main__":
    main()
