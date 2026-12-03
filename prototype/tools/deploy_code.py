#!/usr/bin/env python3
"""Deploy the ease_code port (ease-code/) to the remote server.

Runs ALONGSIDE the existing easeit-app deployment — it never touches the old
app's Caddy routes, systemd unit, or files. The new Express app listens on
127.0.0.1:8001 and is published by Caddy at https://<host>/v2/.

Conventions follow prototype/tools/deploy.py: secrets come from the
environment, tar-over-scp for upload, pexpect for the SSH session.

Env vars:
  EASEIT_SSH_HOST      (default 121.4.18.225)
  EASEIT_SSH_USER      (default root)
  EASEIT_SSH_PASSWORD  (required)
  EASEIT_API_KEY       (required — written to /opt/easeit/code/.env, mode 600)
"""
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

LOCAL = "/Users/zml/aiwork/easeit/ease-code"
REMOTE_CODE = "/opt/easeit/code"
REMOTE_PORT = "8001"

# Files/dirs that must never be uploaded.
EXCLUDE_NAMES = {"node_modules", "dist", ".git", ".env", "public/assets/aistudio"}
# Large PDFs stay out of the repo AND out of the deploy payload.
EXCLUDE_SUFFIX = (".pdf",)

SSH_OPTS = (
    "-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=20"
)


def scp_upload(local, remote):
    """scp with password via pexpect."""
    import pexpect

    child = pexpect.spawn(
        f"scp {SSH_OPTS} -r {local} {USER}@{HOST}:{remote}",
        encoding="utf-8",
        timeout=900,
    )
    try:
        i = child.expect([r"(?i)password:", pexpect.EOF], timeout=30)
        if i == 0:
            child.sendline(PASSWORD)
            child.expect(pexpect.EOF, timeout=900)
    except pexpect.TIMEOUT:
        pass
    child.close(force=True)
    return child.exitstatus


def ssh_run(cmd, timeout=900):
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


def _filter(tarinfo):
    name = tarinfo.name
    for ex in EXCLUDE_NAMES:
        if ex in name.split("/"):
            return None
    if name.endswith(EXCLUDE_SUFFIX):
        return None
    if os.path.isdir(os.path.join(LOCAL, name)) and name == ".":
        return None
    return tarinfo


def make_tar():
    """Build a .tar.gz of the ease-code source (no node_modules, no PDFs)."""
    fd, tar_path = tempfile.mkstemp(suffix=".tar.gz")
    os.close(fd)
    with tarfile.open(tar_path, "w:gz") as tar:
        for entry in sorted(os.listdir(LOCAL)):
            if entry in EXCLUDE_NAMES:
                continue
            full = os.path.join(LOCAL, entry)
            if os.path.isfile(full) and full.endswith(EXCLUDE_SUFFIX):
                continue
            tar.add(
                full,
                arcname=entry,
                filter=lambda ti: None if ti.name.endswith(EXCLUDE_SUFFIX) else ti,
            )
    return tar_path


def main():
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

    print("=== 1. build frontend (base=/v2/) ===")
    build = subprocess.run(
        "npm run build",
        shell=True,
        cwd=LOCAL,
        capture_output=True,
        text=True,
        env={**os.environ, "EASEIT_BASE_PATH": "/v2/"},
        timeout=600,
    )
    print(build.stdout[-1500:])
    if build.returncode != 0:
        print(build.stderr[-2000:])
        sys.exit("frontend build failed")

    print("=== 2. package source + dist ===")
    tar_path = make_tar()
    print(f"  tar: {tar_path} ({os.path.getsize(tar_path) // 1024} KB)")

    print("=== 3. upload ===")
    st = scp_upload(tar_path, "/tmp/easeit-code.tar.gz")
    print(f"  upload exit={st}")
    if st != 0:
        sys.exit("upload failed")

    print("=== 4. install on remote ===")
    cmd = r"""
set -e
echo "--- disk/mem before ---"
df -h / | tail -1
free -m | head -2

echo "--- extract ---"
mkdir -p /opt/easeit/code
tar -xzf /tmp/easeit-code.tar.gz -C /opt/easeit/code
chmod 700 /opt/easeit/code/.env 2>/dev/null || true

echo "--- npm install (prod deps + tsx) ---"
cd /opt/easeit/code
if [ -f package-lock.json ]; then
  npm ci --omit=dev --no-audit --no-fund 2>&1 | tail -3 || npm install --omit=dev --no-audit --no-fund 2>&1 | tail -3
else
  npm install --omit=dev --no-audit --no-fund 2>&1 | tail -3
fi
# tsx is the TS runner used by the service; it lives in devDependencies, so make
# sure it is present even with --omit=dev.
if [ ! -d node_modules/tsx ]; then npm install --no-save --no-audit --no-fund tsx 2>&1 | tail -3; fi

echo "--- env file (mode 600, never in git) ---"
cat > /opt/easeit/code/.env <<'ENVEOF'
EASEIT_API_KEY=__EASEIT_API_KEY__
EASEIT_API_BASE=https://api.siliconflow.cn/v1
EASEIT_MODEL_PRIMARY=deepseek-ai/DeepSeek-V3.2
EASEIT_MODEL_FALLBACK=Qwen/Qwen3.8-27B
EASEIT_TIMEOUT_SIMULATE=45
EASEIT_TIMEOUT_ASSIST=20
EASEIT_TIMEOUT_EVALUATE=150
PORT=8001
NODE_ENV=production
ENVEOF
chmod 600 /opt/easeit/code/.env

echo "--- systemd unit ---"
cat > /etc/systemd/system/easeit-code.service <<'UNITEOF'
[Unit]
Description=Easeit ease_code (React + Express, SiliconFlow) on port 8001
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/easeit/code
EnvironmentFile=/opt/easeit/code/.env
Environment=NODE_ENV=production
Environment=PORT=8001
Environment=PATH=/opt/node/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ExecStart=/opt/node/bin/node /opt/easeit/code/node_modules/tsx/dist/cli.mjs server.ts
Restart=always
RestartSec=5
StandardOutput=append:/opt/easeit/logs/easeit-code.log
StandardError=append:/opt/easeit/logs/easeit-code.log

[Install]
WantedBy=multi-user.target
UNITEOF
systemctl daemon-reload
systemctl enable easeit-code 2>/dev/null || true
systemctl restart easeit-code
sleep 10
echo "service=$(systemctl is-active easeit-code)"

echo "--- caddy: ensure /v2 routes exist (idempotent) ---"
cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak.easecode.$(date +%Y%m%d-%H%M%S)
if ! grep -q '/v2/api/\*' /etc/caddy/Caddyfile; then
  echo "ERROR: /v2 routes missing from Caddyfile — restore from backup and re-add" >&2
  exit 1
fi
systemctl reload caddy 2>/dev/null || systemctl restart caddy
sleep 3

echo "--- checks ---"
curl -s -o /dev/null -w "code_health=%{http_code}\n" --max-time 15 http://127.0.0.1:8001/api/health
curl -s -o /dev/null -w "v2_root=%{http_code}\n" --max-time 15 http://127.0.0.1/v2/
curl -s -o /dev/null -w "v2_health=%{http_code}\n" --max-time 15 http://127.0.0.1/v2/api/health
curl -s -o /dev/null -w "old_root=%{http_code}\n" --max-time 15 http://127.0.0.1/
curl -s -o /dev/null -w "old_api_health=%{http_code}\n" --max-time 15 http://127.0.0.1/api/health

echo "--- disk/mem after ---"
df -h / | tail -1
free -m | head -2
rm -f /tmp/easeit-code.tar.gz
"""
    st, out = ssh_run(cmd.replace("__EASEIT_API_KEY__", api_key), timeout=1800)
    print(out)
    print(f"exit={st}")
    os.unlink(tar_path)
    return 0 if st == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
