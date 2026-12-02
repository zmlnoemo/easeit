#!/usr/bin/env python3
"""本地 sink 服务：接收浏览器 POST 的文本/二进制，保存到指定目录。

用法:
    python3 tools/sink_server.py <outdir> [port]
"""
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8925
_counter = [0]


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        name = self.headers.get("X-Filename") or f"post_{_counter[0]:04d}.bin"
        _counter[0] += 1
        (OUT / name).write_bytes(body)
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        # 允许回读已保存的文件（供浏览器做像素分析）
        path = self.path.split("?")[0].lstrip("/")
        if path:
            f = OUT / path
            if f.exists() and f.is_file():
                self.send_response(200)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Type",
                                 "image/png" if f.suffix == ".png" else
                                 "application/octet-stream")
                self.send_header("Content-Length", str(f.stat().st_size))
                self.end_headers()
                self.wfile.write(f.read_bytes())
                return
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print(f"sink -> {OUT} on :{PORT}", flush=True)
    HTTPServer(("127.0.0.1", PORT), H).serve_forever()
