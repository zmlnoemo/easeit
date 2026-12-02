#!/usr/bin/env python3
"""Deploy Easeit to the remote server via tar-over-ssh (no scp dependency)."""
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time

HOST = os.environ.get("EASEIT_SSH_HOST", "121.4.18.225")
USER = os.environ.get("EASEIT_SSH_USER", "root")
# Password MUST come from the environment (EASEIT_SSH_PASSWORD). Never hardcode it.
PASSWORD = os.environ.get("EASEIT_SSH_PASSWORD", "")
LOCAL = "/Users/zml/aiwork/easeit/easeit-app"
REMOTE_APP = "/opt/easeit/app"
REMOTE_WEB = "/opt/easeit/web"

SSH_OPTS = (
    "-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=20"
)


def run(cmd, timeout=300):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def scp_upload(local, remote):
    """scp with password via sshpass-like approach using pexpect."""
    import pexpect

    child = pexpect.spawn(
        f"scp {SSH_OPTS} -r {local} {USER}@{HOST}:{remote}",
        encoding="utf-8",
        timeout=600,
    )
    try:
        i = child.expect([r"(?i)password:", pexpect.EOF], timeout=30)
        if i == 0:
            child.sendline(PASSWORD)
            child.expect(pexpect.EOF, timeout=600)
    except pexpect.TIMEOUT:
        pass
    child.close(force=True)
    return child.exitstatus


def ssh_run(cmd, timeout=300):
    """Run a command over ssh, streaming output back."""
    import pexpect

    child = pexpect.spawn(
        f"ssh {SSH_OPTS} {USER}@{HOST}",
        encoding="utf-8",
        timeout=timeout,
    )
    try:
        i = child.expect([r"(?i)password:", r"yes/no", pexpect.EOF], timeout=30)
        if i == 0:
            child.sendline(PASSWORD)
        elif i == 1:
            child.sendline("yes")
            child.expect(r"(?i)password:", timeout=30)
            child.sendline(PASSWORD)
        child.expect(r"[#\$]\s*$", timeout=30)
    except (pexpect.TIMEOUT, pexpect.EOF):
        pass

    child.sendline(cmd)
    child.sendline("__DONE_$?__")
    out = ""
    status = -1
    try:
        child.expect(r"__DONE_(\d+)__", timeout=timeout)
        out = child.before
        status = int(child.match.group(1))
    except pexpect.TIMEOUT:
        out = child.before
    finally:
        try:
            child.sendline("exit")
            child.close(force=True)
        except Exception:
            pass
    return status, out


def main():
    # Both secrets come from the environment; nothing is hardcoded in this repo.
    api_key = os.environ.get("EASEIT_API_KEY", "")
    if not api_key:
        sys.exit(
            "EASEIT_API_KEY is not set. Export it before deploying, e.g.\n"
            "  export EASEIT_API_KEY='<siliconflow api key>'"
        )
    if not PASSWORD:
        sys.exit(
            "EASEIT_SSH_PASSWORD is not set. Export it before deploying, e.g.\n"
            "  export EASEIT_SSH_PASSWORD='<server password>'"
        )
    if not re.fullmatch(r"[A-Za-z0-9._\-]+", api_key):
        sys.exit("EASEIT_API_KEY contains unexpected characters; refusing to write it.")

    print("=== 1. upload frontend dist ===")
    os.makedirs(f"{LOCAL}/dist", exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as f:
        tar_path = f.name
    with tarfile.open(tar_path, "w:gz") as tar:
        tar.add(f"{LOCAL}/dist", arcname="dist")
    st = scp_upload(tar_path, "/tmp/easeit-dist.tar.gz")
    print(f"  upload dist exit={st}")

    print("=== 2. upload backend ===")
    with tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False) as f:
        tar_path2 = f.name
    with tarfile.open(tar_path2, "w:gz") as tar:
        tar.add(f"{LOCAL}/server/app", arcname="app")
        tar.add(f"{LOCAL}/server/requirements.txt", arcname="requirements.txt")
    st = scp_upload(tar_path2, "/tmp/easeit-server.tar.gz")
    print(f"  upload server exit={st}")

    print("=== 3. install on remote ===")
    cmd = r"""
set -e
echo "--- extract web ---"
rm -rf /opt/easeit/web/*
tar -xzf /tmp/easeit-dist.tar.gz -C /tmp
cp -r /tmp/dist/* /opt/easeit/web/
echo "--- extract app ---"
rm -rf /opt/easeit/app
mkdir -p /opt/easeit/app
tar -xzf /tmp/easeit-server.tar.gz -C /opt/easeit/app
echo "--- pip install ---"
/opt/easeit/venv/bin/pip install --no-cache-dir --quiet -r /opt/easeit/app/requirements.txt || \
  /opt/easeit/venv/bin/pip install --no-cache-dir --quiet fastapi 'uvicorn[standard]' pydantic httpx
echo "--- env ---"
cat > /etc/easeit/env <<'ENVEOF'
EASEIT_API_KEY=__EASEIT_API_KEY__
EASEIT_API_BASE=https://api.siliconflow.cn/v1
EASEIT_DATA_DIR=/opt/easeit/data
EASEIT_MODEL_ROLEPLAY=deepseek-ai/DeepSeek-V3.2
EASEIT_MODEL_ASSIST=deepseek-ai/DeepSeek-V3.2
EASEIT_MODEL_REPORT=deepseek-ai/DeepSeek-V3.2
EASEIT_MODEL_FALLBACK=Qwen/Qwen3.8-27B
EASEIT_TIMEOUT_ASSIST=12
EASEIT_TIMEOUT_ROLEPLAY=45
EASEIT_TIMEOUT_REPORT=90
ENVEOF
chmod 600 /etc/easeit/env
chown root:easeit /etc/easeit/env
echo "--- perms ---"
chown -R easeit:easeit /opt/easeit/web /opt/easeit/app /opt/easeit/data /opt/easeit/logs
echo "--- restart ---"
systemctl restart easeit
sleep 6
systemctl is-active easeit
echo "--- caddy reload ---"
systemctl reload caddy 2>/dev/null || systemctl restart caddy
echo "--- checks ---"
curl -s -o /dev/null -w "api_health=%{http_code}\n" --max-time 10 http://127.0.0.1:8000/api/health
curl -s -o /dev/null -w "web=%{http_code}\n" --max-time 10 http://127.0.0.1/
curl -s -o /dev/null -w "caddy_api=%{http_code}\n" --max-time 10 http://127.0.0.1/api/health
rm -f /tmp/easeit-dist.tar.gz /tmp/easeit-server.tar.gz
echo "--- disk ---"
df -h / | tail -1
free -m | head -2
"""
    st, out = ssh_run(cmd.replace("__EASEIT_API_KEY__", api_key), timeout=600)
    print(out)
    print(f"exit={st}")
    return 0 if st == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
