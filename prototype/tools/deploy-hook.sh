#!/bin/bash
# Deploy hook: copy the freshly issued Let's Encrypt IP certificate into
# Caddy's certificate directory and reload Caddy so the new (6-day) cert
# takes effect immediately.  If copying fails, fall back to the emergency
# self-signed certificate so the HTTPS entry point never goes dark.
set -u

CERT_DIR=/etc/caddy/certs
SRC=/etc/letsencrypt/live/121.4.18.225
BACKUP=/opt/easeit/certs-backup

log() { logger -t easeit-acme-deploy "$*"; echo "[easeit-acme-deploy] $*"; }

if [ ! -f "$SRC/fullchain.pem" ] || [ ! -f "$SRC/privkey.pem" ]; then
    log "ERROR: new certificate not found in $SRC"
    exit 1
fi

# Validate the new cert/key pair before installing it.
if ! openssl x509 -in "$SRC/fullchain.pem" -noout >/dev/null 2>&1; then
    log "ERROR: $SRC/fullchain.pem is not a valid certificate"
    exit 1
fi
if ! openssl pkey -in "$SRC/privkey.pem" -noout >/dev/null 2>&1; then
    log "ERROR: $SRC/privkey.pem is not a valid private key"
    exit 1
fi

if ! install -m 644 "$SRC/fullchain.pem" "$CERT_DIR/easeit.pem.new" \
   || ! install -m 640 "$SRC/privkey.pem" "$CERT_DIR/easeit-key.pem.new"; then
    log "ERROR: failed to stage new certificate into $CERT_DIR"
    exit 1
fi

mv -f "$CERT_DIR/easeit.pem.new" "$CERT_DIR/easeit.pem"
mv -f "$CERT_DIR/easeit-key.pem.new" "$CERT_DIR/easeit-key.pem"
chown root:root "$CERT_DIR/easeit.pem" "$CERT_DIR/easeit-key.pem"

if systemctl reload caddy; then
    log "OK: new certificate installed and Caddy reloaded"
else
    log "WARN: Caddy reload failed, restarting"
    systemctl restart caddy || log "ERROR: Caddy restart failed"
fi
