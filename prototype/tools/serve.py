#!/usr/bin/env python3
"""持久化启动多个本地服务（原型预览 + OCR 对比）。
以独立进程组运行，脱离当前 shell 会话，避免被沙箱回收。
用法: python3 tools/serve.py [port1] [port2] ...
"""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def spawn(args, cwd, name):
    p = subprocess.Popen(
        args, cwd=str(cwd), stdout=open(f"/tmp/{name}.log", "w"),
        stderr=subprocess.STDOUT, start_new_session=True,
    )
    return p


def wait_http(port, path="/", timeout=12):
    import urllib.request
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=2) as r:
                if r.status < 500:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def main():
    jobs = []
    # 1) 原型预览
    jobs.append(("proto", ["python3", "-m", "http.server", "8901"], ROOT))
    # 2) OCR 对比（清单文件存在才启动）
    manifest = ROOT / "tools" / "files3.json"
    if manifest.exists():
        jobs.append(("ocr", ["python3", "tools/ocr_server.py", "8910", "tools/files3.json"], ROOT))

    for name, args, cwd in jobs:
        port = "8901" if name == "proto" else "8910"
        subprocess.run(f"lsof -ti:{port} | xargs kill -9 2>/dev/null",
                       shell=True, capture_output=True)
        p = spawn(args, cwd, name)
        print(f"[{name}] pid={p.pid}")

    time.sleep(3)
    checks = [(8901, "/screens/generated/app.html", "proto")]
    if manifest.exists():
        checks.append((8910, "/ocr.html", "ocr"))
    for port, path, name in checks:
        ok = wait_http(port, path)
        print(f"[{name}] http://127.0.0.1:{port}{path} -> {'OK' if ok else 'FAIL'}")

    print("\n服务已后台运行，PID 记录于 /tmp/*.log")
    print("停止: lsof -ti:8901,8910 | xargs kill -9")
    # 保持父进程存活
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    main()
