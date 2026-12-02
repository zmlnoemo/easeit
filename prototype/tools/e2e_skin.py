#!/usr/bin/env python3
"""用 CDP 驱动 headless Chrome，端到端验证 MCP 皮肤交互链路。

用法：python3 tools/e2e_skin.py [--shots]
"""
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
BASE = "http://localhost:8912"
SHOTS = ROOT / "screens" / "e2e"
PORT = 9333


# ---------- 极简 CDP 客户端 ----------
class CDP:
    def __init__(self, ws_url):
        import base64, hashlib, os as _os, socket as _s
        u = ws_url.replace("ws://", "")
        hostport, path = u.split("/", 1)
        host, port = hostport.split(":")
        self.sock = _s.create_connection((host, int(port)))
        self.sock.settimeout(30)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (f"GET /{path} HTTP/1.1\r\nHost: {hostport}\r\n"
               f"Upgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.sock.recv(4096)
        self.buf = buf.split(b"\r\n\r\n", 1)[1]
        self.msg_id = 0

    def _recv(self, n):
        while len(self.buf) < n:
            d = self.sock.recv(65536)
            if not d:
                raise IOError("socket closed")
            self.buf += d
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, method, params=None, timeout=30):
        self.msg_id += 1
        mid = self.msg_id
        payload = json.dumps({"id": mid, "method": method,
                              "params": params or {}}).encode()
        # 客户端->服务器 必须加掩码
        import os as _os
        mask = _os.urandom(4)
        n = len(payload)
        hdr = bytearray([0x81])
        if n < 126:
            hdr.append(0x80 | n)
        elif n < 65536:
            hdr.append(0x80 | 126); hdr += n.to_bytes(2, "big")
        else:
            hdr.append(0x80 | 127); hdr += n.to_bytes(8, "big")
        hdr += mask
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(hdr) + masked)

        deadline = time.time() + timeout
        while time.time() < deadline:
            b0, b1 = self._recv(2)
            ln = b1 & 0x7F
            if ln == 126:
                ln = int.from_bytes(self._recv(2), "big")
            elif ln == 127:
                ln = int.from_bytes(self._recv(8), "big")
            data = self._recv(ln)
            msg = json.loads(data)
            if msg.get("id") == mid:
                return msg
        raise TimeoutError(method)

    def eval(self, expr, await_promise=False):
        r = self.send("Runtime.evaluate", {
            "expression": expr, "returnByValue": True,
            "awaitPromise": await_promise})
        res = r.get("result", {})
        if "exceptionDetails" in res:
            return {"__error": str(res["exceptionDetails"])[:400]}
        return res.get("result", {}).get("value")

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def chrome_start(port):
    prof = pathlib.Path("/tmp/cdp_profile_easeit")
    shutil.rmtree(prof, ignore_errors=True)
    p = subprocess.Popen([
        CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--remote-debugging-port=%d" % port,
        "--user-data-dir=%s" % prof,
        "--window-size=1500,1000", "--hide-scrollbars",
        "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            j = json.loads(urllib.request.urlopen(
                f"http://127.0.0.1:{port}/json/version").read())
            return p, j["webSocketDebuggerUrl"]
        except Exception:
            time.sleep(0.4)
    raise RuntimeError("Chrome 未就绪")


DRIVER = r"""
window.__L = [];
window.__findInFrame = function(text) {
  const frame = document.getElementById('mcpSkin');
  if (!frame) return null;
  const doc = frame.contentDocument; if (!doc) return null;
  const root = doc.getElementById('frame') || doc.body;
  const norm = s => (s||'').replace(/\s+/g,'').replace(/[，。！？、]/g,'');
  const want = norm(text);
  let best = null;
  root.querySelectorAll('p,span,div,button,a').forEach(el => {
    let hit=false;
    for (const n of el.childNodes) if (n.nodeType===3 && norm(n.textContent).indexOf(want)>=0) {hit=true;break;}
    if(!hit) return;
    let nested=false;
    for (const c of el.children) if (norm(c.textContent).indexOf(want)>=0) {nested=true;break;}
    if(!nested) best=el;
  });
  return best;
};
window.__clickText = function(text) {
  const el = window.__findInFrame(text);
  if (!el) { window.__L.push('MISS: '+text); return false; }
  el.click(); window.__L.push('CLICK: '+text); return true;
};
window.__state = function() {
  const on = document.querySelector('.page.on');
  const f = document.getElementById('mcpSkin');
  let bound='?';
  try { bound = f.contentWindow.__mcpBound; } catch(e){}
  return { page: on?on.id:null, skin: (f.getAttribute('src')||'').split('/').pop().split('?')[0], bound: bound };
};
"""


def main():
    SHOTS.mkdir(parents=True, exist_ok=True)
    p, ws = chrome_start(PORT)
    cdp = CDP(ws)
    try:
        t = cdp.send("Target.createTarget", {"url": f"{BASE}/index.html"})
        tid = t["result"]["targetId"]
        tt = cdp.send("Target.attachToTarget", {"targetId": tid, "flatten": True})
        # 简化：直接用 page session
        sess = tt["result"]["sessionId"]

        # 需要 sessionId 版本的 send
        def scmd(method, params=None, timeout=30):
            cdp.msg_id += 1
            mid = cdp.msg_id
            payload = json.dumps({"id": mid, "method": method,
                                  "params": params or {}, "sessionId": sess}).encode()
            import os as _os
            mask = _os.urandom(4)
            n = len(payload)
            hdr = bytearray([0x81])
            if n < 126:
                hdr.append(0x80 | n)
            elif n < 65536:
                hdr.append(0x80 | 126); hdr += n.to_bytes(2, "big")
            else:
                hdr.append(0x80 | 127); hdr += n.to_bytes(8, "big")
            hdr += mask
            masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            cdp.sock.sendall(bytes(hdr) + masked)
            deadline = time.time() + timeout
            while time.time() < deadline:
                b0, b1 = cdp._recv(2)
                ln = b1 & 0x7F
                if ln == 126:
                    ln = int.from_bytes(cdp._recv(2), "big")
                elif ln == 127:
                    ln = int.from_bytes(cdp._recv(8), "big")
                data = cdp._recv(ln)
                msg = json.loads(data)
                if msg.get("id") == mid:
                    return msg
            raise TimeoutError(method)

        def ev(expr):
            r = scmd("Runtime.evaluate", {"expression": expr, "returnByValue": True})
            res = r.get("result", {})
            if "exceptionDetails" in res:
                return {"__error": str(res["exceptionDetails"])[:300]}
            return res.get("result", {}).get("value")

        scmd("Page.enable")
        scmd("Runtime.enable")
        time.sleep(7)

        print("== 初始状态 ==")
        print(ev("window.__state ? window.__state() : 'driver-not-ready'"))

        ev(DRIVER)

        steps = [
            ("点击『模拟训练』", "window.__clickText('模拟训练')", 2.5, "01_config"),
            ("点击『进入模拟练习』", "window.__clickText('进入模拟练习')", 2.5, "02_train"),
            ("点击『结束并评估』", "window.__clickText('结束并评估')", 2.5, "03_report"),
        ]

        for label, expr, wait, shot in steps:
            print(f"\n== {label} ==")
            print("  click:", ev(expr))
            time.sleep(wait)
            print("  state:", ev("window.__state()"))
            scmd("Page.captureScreenshot", {"format": "png"})
            r = scmd("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})
            import base64
            data = r.get("result", {}).get("data")
            if data:
                (SHOTS / f"{shot}.png").write_bytes(base64.b64decode(data))
                print(f"  shot -> screens/e2e/{shot}.png")

        print("\n== 日志 ==")
        for l in (ev("window.__L") or []):
            print("  ", l)
    finally:
        cdp.close()
        try:
            p.terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
