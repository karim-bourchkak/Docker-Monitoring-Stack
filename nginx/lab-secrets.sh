#!/bin/sh
# Erzeugt beim ersten Start ein selbstsigniertes Zertifikat sowie die
# htpasswd-Datei fuer die ueber nginx veroeffentlichten Monitoring-Oberflaechen.
# Die Dateien liegen in /etc/nginx/secrets und sind per .gitignore ausgeschlossen.
set -eu

SECRETS_DIR=/etc/nginx/secrets
mkdir -p "$SECRETS_DIR"

if [ ! -s "$SECRETS_DIR/tls.crt" ] || [ ! -s "$SECRETS_DIR/tls.key" ]; then
    echo "[secrets] Erzeuge selbstsigniertes TLS-Zertifikat fuer localhost"
    openssl req -x509 -nodes -newkey rsa:2048 -days 825 \
        -keyout "$SECRETS_DIR/tls.key" \
        -out "$SECRETS_DIR/tls.crt" \
        -subj "/CN=localhost" \
        -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" 2>/dev/null
fi

: "${MONITORING_ADMIN_USER:=admin}"
: "${MONITORING_ADMIN_PASSWORD:?MONITORING_ADMIN_PASSWORD fehlt in .env}"

# htpasswd wird bei jedem Start neu geschrieben, damit eine Passwortaenderung
# in .env ohne Loeschen des Zertifikats wirksam wird.
HASH=$(printf '%s' "$MONITORING_ADMIN_PASSWORD" | openssl passwd -apr1 -stdin)
printf '%s:%s\n' "$MONITORING_ADMIN_USER" "$HASH" > "$SECRETS_DIR/nginx.htpasswd"

# Der Schlüssel bleibt nur für root lesbar. Die htpasswd-Datei muss dagegen für
# die nginx-Worker (Benutzer "nginx") lesbar sein, sonst antwortet nginx mit 500.
chmod 600 "$SECRETS_DIR/tls.key"
chmod 644 "$SECRETS_DIR/nginx.htpasswd"
echo "[secrets] TLS-Zertifikat und htpasswd sind bereit"
