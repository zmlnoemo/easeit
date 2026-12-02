#!/usr/bin/env python3
"""以 launchd 作业方式启动 CIMD 授权流程，使其完全脱离终端会话存活。

macOS 没有 setsid，用 launchctl submit 让进程由 launchd 托管。
"""
import plistlib
import subprocess
import sys
from pathlib import Path

ROOT = Path("/Users/zml/aiwork/easeit/prototype")
LOG = Path("/tmp/cimd.log")
PLIST = Path.home() / "Library" / "LaunchAgents" / "local.figma-mcp-cimd.plist"


def main():
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "Label": "local.figma-mcp-cimd",
        "ProgramArguments": ["/usr/bin/python3", "-u", str(ROOT / "tools" / "figma_mcp_cimd.py")],
        "WorkingDirectory": str(ROOT),
        "StandardOutPath": str(LOG),
        "StandardErrorPath": str(LOG),
        "RunAtLoad": True,
        "KeepAlive": False,
        "ProcessType": "Interactive",
        "EnvironmentVariables": {
            "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
            "HOME": str(Path.home()),
        },
    }
    PLIST.write_bytes(plistlib.dumps(data))

    # 清理旧的
    subprocess.run(["launchctl", "remove", "local.figma-mcp-cimd"],
                   capture_output=True)
    r = subprocess.run(["launchctl", "load", "-w", str(PLIST)], capture_output=True, text=True)
    print("launchctl load:", r.stdout.strip() or r.stderr.strip())
    print(f"日志: {LOG}")


if __name__ == "__main__":
    main()
