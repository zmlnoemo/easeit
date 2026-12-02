#!/usr/bin/env python3
"""Run a command on the remote server over SSH, feeding the password via pexpect.

Usage:
  python3 remote.py "<shell command>"
  python3 remote.py --upload <local> <remote>
  python3 remote.py --download <remote> <local>
"""
import os
import sys

import pexpect

HOST = os.environ.get("EASEIT_SSH_HOST", "121.4.18.225")
USER = os.environ.get("EASEIT_SSH_USER", "root")
# Password MUST come from the environment (EASEIT_SSH_PASSWORD). Never hardcode it.
PASSWORD = os.environ.get("EASEIT_SSH_PASSWORD", "")
TIMEOUT = 60


def _require_password():
    if not PASSWORD:
        sys.exit(
            "EASEIT_SSH_PASSWORD is not set. Export it before running this script, e.g.\n"
            "  export EASEIT_SSH_PASSWORD='<server password>'"
        )
    return PASSWORD


def sh(cmd, timeout=TIMEOUT):
    """Run cmd, return (exit_status, stdout)."""
    child = pexpect.spawn(
        f"ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null "
        f"-o ConnectTimeout=15 {USER}@{HOST}",
        encoding="utf-8",
        timeout=timeout,
    )
    child.logfile_read = None
    try:
        i = child.expect([r"(?i)password:", r"yes/no", pexpect.EOF], timeout=20)
        if i == 0:
            child.sendline(PASSWORD)
        elif i == 1:
            child.sendline("yes")
            child.expect(r"(?i)password:", timeout=20)
            child.sendline(PASSWORD)
        child.expect(r"(?i)password:", timeout=20)
        child.sendline(PASSWORD)
    except pexpect.TIMEOUT:
        pass
    except Exception as e:
        pass

    # wait for the prompt
    try:
        child.expect(r"[#\$]\s*$", timeout=timeout)
    except pexpect.TIMEOUT:
        pass

    child.sendline(cmd)
    child.sendline("__ECHO_DONE_$?__")
    out = ""
    try:
        child.expect(r"__ECHO_DONE_(\d+)__", timeout=timeout)
        out = child.before
        status = int(child.match.group(1))
    except pexpect.TIMEOUT:
        out = child.before
        status = -1
    finally:
        child.sendline("exit")
        child.close(force=True)
    return status, out.strip()


if __name__ == "__main__":
    _require_password()
    if sys.argv[1] == "--upload":
        src, dst = sys.argv[2], sys.argv[3]
        st, out = sh(f"cat > {dst} <<'__EOF__'\n", timeout=30)
        # fallback: use scp via pexpect
        child = pexpect.spawn(
            f"scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null {src} {USER}@{HOST}:{dst}",
            encoding="utf-8", timeout=300)
        child.expect([r"(?i)password:", pexpect.EOF], timeout=30)
        if child.after and "assword" in str(child.after):
            child.sendline(PASSWORD)
        child.expect(pexpect.EOF, timeout=300)
        print(f"upload {src} -> {dst} status={child.exitstatus}")
    elif sys.argv[1] == "--download":
        src, dst = sys.argv[2], sys.argv[3]
        child = pexpect.spawn(
            f"scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null {USER}@{HOST}:{src} {dst}",
            encoding="utf-8", timeout=300)
        child.expect([r"(?i)password:", pexpect.EOF], timeout=30)
        if child.after and "assword" in str(child.after):
            child.sendline(PASSWORD)
        child.expect(pexpect.EOF, timeout=300)
        print(f"download {src} -> {dst} status={child.exitstatus}")
    else:
        cmd = sys.argv[1]
        st, out = sh(cmd, timeout=int(os.environ.get("REMOTE_TIMEOUT", "60")))
        print(out)
        sys.exit(0 if st == 0 else 1)
