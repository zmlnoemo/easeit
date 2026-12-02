#!/usr/bin/env python3
"""Figma MCP Server OAuth —— 最终版。

关键参数（逆向自 Cursor 3.27 extensions/cursor-mcp/dist/main.js + Figma 的
.well-known/oauth-authorization-server 元数据）：

  1. resource (RFC 8707) = https://mcp.figma.com/mcp
     授权页和 token 请求都必须带，否则 token 交换失败。
  2. client 认证：Figma 声明 token_endpoint_auth_methods_supported =
     ["client_secret_basic", "client_secret_post"]，不含 "none"。
     Cursor 的选择逻辑在有 client_secret 时优先 client_secret_basic
     （HTTP Basic 头 base64(client_id:client_secret)）。
  3. iss (RFC 9207)：Figma 声明 authorization_response_iss_parameter_supported
     = true，授权回调会带 iss=https://api.figma.com，token 请求需原样回传。
  4. PKCE 必须为 S256（code_challenge_methods_supported 只有 S256）。

授权页的 state/code_challenge 有时效，故每 ROUND_SECONDS 秒自动轮换并重开标签页。
"""
import base64
import hashlib
import http.server
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REGISTER = "https://api.figma.com/v1/oauth/mcp/register"
AUTH = "https://www.figma.com/oauth/mcp"
TOKEN = "https://api.figma.com/v1/oauth/token"
PORTAL_CALLBACK = "https://www.cursor.com/agents/mcp/oauth/callback"
RESOURCE = "https://mcp.figma.com/mcp"
SCOPE = "mcp:connect"
UA = "Cursor/3.27.22"
ROUND_SECONDS = 240
OUT = Path.home() / ".cursor" / "mcp-figma-auth.json"


def post_json(url, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def post_form(url, data, basic=None):
    hdrs = {
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": UA,
        "Accept": "application/json",
    }
    if basic:
        hdrs["Authorization"] = "Basic " + base64.b64encode(basic.encode()).decode()
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), method="POST")
    for k, v in hdrs.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return 200, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:250]


def open_tab(url):
    if os.environ.get("FIGMA_NO_BROWSER"):
        return
    subprocess.run(["osascript", "-e", f'''
tell application "Google Chrome"
  activate
  make new tab at end of tabs of front window with properties {{URL:"{url}"}}
end tell'''], capture_output=True, timeout=20)


def close_stale(keep):
    if os.environ.get("FIGMA_NO_BROWSER"):
        return
    subprocess.run(["osascript", "-e", f'''
tell application "Google Chrome"
  try
    repeat with w in windows
      repeat with i from (count of tabs of w) to 1 by -1
        set u to URL of tab i of w
        if u contains "figma.com/oauth" then
          if u contains "{keep}" then
            set active tab index of w to i
          else
            close tab i of w
          end if
        end if
      end repeat
    end repeat
  end try
end tell'''], capture_output=True, timeout=15)


def kill_stale():
    try:
        out = subprocess.run(["pgrep", "-f", "figma_oauth_cursor.py"],
                             capture_output=True, text=True, timeout=10).stdout.split()
        for pid in out:
            if pid and int(pid) != os.getpid():
                try:
                    os.kill(int(pid), 9)
                except Exception:
                    pass
    except Exception:
        pass


def main():
    kill_stale()
    time.sleep(1)

    # 固定端口，避免每次注册都换 redirect_uri
    port = 59665
    redirect = f"http://127.0.0.1:{port}/callback"

    print("[1/3] 注册 OAuth 客户端…", flush=True)
    reg = None
    for attempt in range(1, 6):
        try:
            reg = post_json(REGISTER, {
                "redirect_uris": [PORTAL_CALLBACK, redirect],
                "token_endpoint_auth_method": "client_secret_post",
                "grant_types": ["authorization_code", "refresh_token"],
                "response_types": ["code"],
                "client_name": "Cursor",
                "scope": SCOPE,
            })
            break
        except urllib.error.HTTPError as e:
            print(f"      第{attempt}次注册失败 HTTP {e.code} {e.read().decode()[:120]}", flush=True)
            time.sleep(4 * attempt)
        except Exception as e:
            print(f"      第{attempt}次注册异常 {type(e).__name__}", flush=True)
            time.sleep(4 * attempt)
    if not reg:
        print("注册失败")
        sys.exit(1)

    cid = reg["client_id"]
    cs = reg.get("client_secret") or ""
    print(f"      client_id = {cid}", flush=True)
    print(f"      secret    = {'有' if cs else '无'}", flush=True)

    got = {}
    lock = threading.Lock()

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.urlparse(self.path)
            p = urllib.parse.parse_qs(q.query)
            if q.path == "/callback":
                with lock:
                    got.update({k: v[0] for k, v in p.items()})
            ok = "code" in got
            html = ("<html><head><meta charset='utf-8'><style>body{font:16px -apple-system;"
                    "display:flex;height:100vh;align-items:center;justify-content:center;"
                    "background:#F7F9FC;color:#042E5A;text-align:center}</style></head><body>"
                    + ("<div><h2>✅ 授权成功</h2><p>可以关闭此页面，回到终端。</p></div>"
                       if ok else
                       f"<div><h2>❌ 失败</h2><p>{got.get('error')}</p></div>")
                    + "</body></html>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode())

        def log_message(self, *a):
            pass

    # ThreadingHTTPServer：单线程 HTTPServer 的 shutdown() 会死锁
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    print("\n[2/3] 打开授权页（每轮自动续期）…", flush=True)
    verifiers = {}
    round_no = 0
    while True:
        round_no += 1
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = secrets.token_urlsafe(24)
        verifiers[state] = verifier
        params = {
            "response_type": "code",
            "client_id": cid,
            "redirect_uri": redirect,
            "scope": SCOPE,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "resource": RESOURCE,
        }
        url = AUTH + "?" + urllib.parse.urlencode(params)
        print(f"\n      ── 第 {round_no} 轮 ── {time.strftime('%H:%M:%S')}", flush=True)
        print(f"      {url}", flush=True)
        try:
            Path("/tmp/figma_oauth_url.txt").write_text(url, encoding="utf-8")
        except Exception:
            pass
        open_tab(url)
        time.sleep(4)
        close_stale(state)

        deadline = time.time() + ROUND_SECONDS
        while time.time() < deadline:
            with lock:
                if "code" in got or "error" in got:
                    break
            time.sleep(0.5)
        with lock:
            if "code" in got or "error" in got:
                break
        print(f"      本轮未完成，{ROUND_SECONDS}s 后自动换新链接…", flush=True)

    srv.shutdown()
    srv.server_close()

    if "error" in got:
        print(f"\n授权失败: {got.get('error')}", flush=True)
        sys.exit(1)

    code = got["code"]
    iss = got.get("iss")
    used_state = got.get("state")
    verifier = verifiers.get(used_state)
    if not verifier:
        print("state 不匹配")
        sys.exit(1)
    print(f"\n      code = {code}", flush=True)
    print(f"      iss  = {iss}", flush=True)

    print("\n[3/3] 交换 access_token…", flush=True)
    base = {
        "grant_type": "authorization_code",
        "code": code,
        "code_verifier": verifier,
        "redirect_uri": redirect,
        "client_id": cid,
        "resource": RESOURCE,
    }
    if iss:
        base["iss"] = iss

    basic = f"{cid}:{cs}" if cs else None
    combos = [
        ("Basic + body secret + iss", {"client_secret": cs}, basic),
        ("Basic only + iss", {}, basic),
        ("Basic + resource only", {"resource": RESOURCE}, basic),
        ("post secret + iss", {"client_secret": cs}, None),
        ("post secret + resource", {"client_secret": cs, "resource": RESOURCE}, None),
        ("post secret + iss + resource", {"client_secret": cs, "iss": iss or "", "resource": RESOURCE}, None),
        ("bare + iss + resource", {"iss": iss or "", "resource": RESOURCE}, None),
    ]

    tok = None
    for desc, extra, auth in combos:
        payload = dict(base)
        payload.update(extra)
        c, r = post_form(TOKEN, payload, basic=auth)
        print(f"      [{desc}] -> {c} {str(r)[:150]}", flush=True)
        if c == 200:
            tok = r
            print(f"      ✓ 命中组合: {desc}", flush=True)
            break
        time.sleep(0.5)

    if not tok:
        print("\n全部组合失败", flush=True)
        sys.exit(1)

    at = tok.get("access_token")
    if not at:
        print("返回中无 access_token:", json.dumps(tok)[:300])
        sys.exit(1)

    cred = {
        "mcpServers": {
            "figma": {
                "url": "https://mcp.figma.com/mcp",
                "headers": {"Authorization": f"Bearer {at}"},
            }
        },
        "_oauth": {
            "access_token": at,
            "refresh_token": tok.get("refresh_token"),
            "expires_in": tok.get("expires_in"),
            "client_id": cid,
            "client_secret": cs,
            "token_endpoint": TOKEN,
            "scope": SCOPE,
            "resource": RESOURCE,
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(cred, indent=1), encoding="utf-8")
    os.chmod(OUT, 0o600)
    print(f"\n✓ 授权成功，token 已保存到 {OUT}", flush=True)
    print(f"  expires_in = {tok.get('expires_in')}s", flush=True)
    print(f"  refresh    = {'有' if tok.get('refresh_token') else '无'}", flush=True)


if __name__ == "__main__":
    main()
