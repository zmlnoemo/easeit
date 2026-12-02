#!/usr/bin/env python3
"""为裸 IP 签发自签证书并配置 Caddy HTTPS。

为什么不用 sslip.io 域名：
  实测从外网访问 https://easeit.121-4-18-225.sslip.io 时，TLS 握手在
  ~19ms 内被 RST 重置（errno 54），而服务器本地 curl 同一地址返回 200。
  这是典型的按 SNI 域名做的链路拦截 —— 腾讯云/GFW 会看到 ClientHello 里的
  sslip.io 就重置。裸 IP 不带可过滤的域名，且 CNI 云服务器本身也是这么访问的。

为什么需要 HTTPS：
  麦克风相关 API（getUserMedia / MediaRecorder / SpeechRecognition）只在
  安全上下文（https 或 localhost）可用。纯 HTTP 站点上
  navigator.mediaDevices === undefined，录音、实时音量、语音输入全部失效。

证书说明：自签证书浏览器会提示不受信任，用户手动放行后 origin 即成为
secure context，麦克风 API 即可用。
"""
import os
import subprocess
import sys
import tarfile
import tempfile

HOST = "121.4.18.225"
DOMAIN = "easeit.121-4-18-225.sslip.io"
REMOTE_DIR = "/etc/caddy/certs"
REMOTE = "/Users/zml/aiwork/easeit/prototype/tools/remote.py"

CADDYFILE = f""":80 {{
\tencode zstd gzip
\troot * /opt/easeit/web
\thandle /api/* {{
\t\treverse_proxy 127.0.0.1:8000
\t}}
\thandle {{
\t\ttry_files {{path}} /index.html
\t\tfile_server
\t}}
}}

# 自签证书的 HTTPS 入口：让浏览器把站点视为 secure context，
# 从而开放 navigator.mediaDevices（麦克风 / 录音 / 语音识别）。
https://{HOST} {{
\ttls {REMOTE_DIR}/easeit.pem {REMOTE_DIR}/easeit-key.pem
\tencode zstd gzip
\troot * /opt/easeit/web
\thandle /api/* {{
\t\treverse_proxy 127.0.0.1:8000
\t}}
\thandle {{
\t\ttry_files {{path}} /index.html
\t\tfile_server
\t}}
}}
"""


def run(cmd, timeout=200):
    p = subprocess.run(
        ["python3", REMOTE, cmd],
        capture_output=True, text=True, timeout=timeout,
    )
    return p.stdout + p.stderr


def make_certs(tmp):
    """生成带 IP SAN 的自签证书"""
    key = os.path.join(tmp, "easeit-key.pem")
    crt = os.path.join(tmp, "easeit.pem")
    cnf = os.path.join(tmp, "openssl.cnf")
    with open(cnf, "w") as f:
        f.write(
            "[req]\n"
            "distinguished_name=dn\n"
            "x509_extensions=ext\n"
            "prompt=no\n"
            "[dn]\n"
            f"CN={HOST}\n"
            "[ext]\n"
            "basicConstraints=critical,CA:FALSE\n"
            "keyUsage=critical,digitalSignature,keyEncipherment\n"
            "extendedKeyUsage=serverAuth\n"
            f"subjectAltName=IP:{HOST},DNS:{DOMAIN}\n"
        )
    subprocess.run(
        [
            "openssl", "req", "-x509", "-nodes",
            "-newkey", "rsa:2048",
            "-keyout", key, "-out", crt,
            "-days", "825",
            "-config", cnf,
        ],
        check=True,
        capture_output=True,
    )
    return key, crt


def main():
    tmp = tempfile.mkdtemp(prefix="easeit-cert-")
    print("=== 1. 生成自签证书（带 IP SAN）===")
    key, crt = make_certs(tmp)
    print(subprocess.run(["openssl", "x509", "-in", crt, "-noout", "-subject", "-ext", "subjectAltName"],
                         capture_output=True, text=True).stdout)

    # 打包，一次 scp 传上去
    tar_path = os.path.join(tmp, "certs.tar")
    with tarfile.open(tar_path, "w") as t:
        t.add(crt, arcname="easeit.pem")
        t.add(key, arcname="easeit-key.pem")
    with open(os.path.join(tmp, "Caddyfile"), "w") as f:
        f.write(CADDYFILE)

    print("=== 2. 上传证书与配置 ===")
    print(run(f"mkdir -p {REMOTE_DIR}"))
    for local, remote in [
        (tar_path, "/tmp/easeit-certs.tar"),
        (os.path.join(tmp, "Caddyfile"), "/etc/caddy/Caddyfile"),
    ]:
        p = subprocess.run(
            ["python3", REMOTE, "--upload", local, remote],
            capture_output=True, text=True, timeout=200,
        )
        print(p.stdout.strip())

    print("=== 3. 解包并重载 ===")
    print(run(f"tar -xf /tmp/easeit-certs.tar -C {REMOTE_DIR} && chmod 600 {REMOTE_DIR}/easeit-key.pem && ls -l {REMOTE_DIR}"))
    print(run("caddy validate --config /etc/caddy/Caddyfile 2>&1 | tail -3"))
    print(run("systemctl reload caddy 2>&1 | tail -2; sleep 6; systemctl is-active caddy"))

    print("=== 4. 服务器本地验证 ===")
    print(run(f"curl -s -o /dev/null -w 'http=%{{http_code}}\\n' --max-time 10 http://127.0.0.1/"))
    print(run(f"curl -sk -o /dev/null -w 'https_local=%{{http_code}}\\n' --max-time 10 https://{HOST}/"))
    print(run(f"curl -sk --max-time 10 https://{HOST}/api/health"))

    return 0


if __name__ == "__main__":
    sys.exit(main())
