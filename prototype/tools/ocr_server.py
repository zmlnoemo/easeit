#!/usr/bin/env python3
"""启动 OCR 服务：在 /ocr.html 注入待识别文件清单，接收 POST 回传结果。
用法: python3 tools/ocr_server.py <port> <file.json>
"""
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8910
FILES = json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv) > 2 else []
ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "screens" / "_struct" / "ocr_results.json"

HTML = (ROOT / "tools" / "ocr2.html").read_text(encoding="utf-8")
HTML = HTML.replace("const FILES = window.__FILES__ || [];",
                    f"const FILES = {json.dumps(FILES, ensure_ascii=False)};")

# ocr3.html：画布切带 OCR（自带逻辑，无需 FILES 注入）
HTML3 = (ROOT / "tools" / "ocr3.html").read_text(encoding="utf-8")
if FILES:
    src = FILES[0].get("url", "")
    HTML3 = HTML3.replace("window.__SRC__ || '/screens/figma_tiles/figma_canvas_zoom100.png'",
                          f"'{src}'")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/ocr.html":
            self._send(200, HTML.encode())
        elif p == "/ocr3.html":
            self._send(200, HTML3.encode())
        elif p.startswith("/screens/"):
            f = ROOT / p.lstrip("/")
            if f.exists():
                self._send(200, f.read_bytes(), "image/png")
            else:
                self._send(404, b"nf")
        elif p.startswith("/vendor/"):
            f = ROOT / "tools" / p.lstrip("/")
            if f.exists():
                ct = "application/javascript" if f.suffix == ".js" else "application/wasm"
                self._send(200, f.read_bytes(), ct)
            else:
                self._send(404, b"nf")
        elif p.startswith("/tessdata/"):
            f = ROOT / "tools" / p.lstrip("/")
            if f.exists():
                ct = "application/gzip" if f.suffix == ".gz" else "application/octet-stream"
                self._send(200, f.read_bytes(), ct)
            else:
                self._send(404, b"nf")
        elif p == "/files.json":
            self._send(200, json.dumps(FILES).encode(), "application/json")
        else:
            self._send(404, b"nf")

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        try:
            d = json.loads(body)
            data = json.loads(RESULTS.read_text()) if RESULTS.exists() else []
            data.append(d)
            RESULTS.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            print("OCR:", d.get("name"), "len", len(d.get("text", "")), flush=True)
        except Exception as e:
            print("post err", e, flush=True)
        self._send(200, b"ok", "text/plain")


if __name__ == "__main__":
    print(f"serving OCR on {PORT} files={len(FILES)}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
