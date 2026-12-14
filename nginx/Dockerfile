FROM nginx:1.27-alpine@sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10

# Sicherheitsupdates der Alpine-Pakete einspielen; OpenSSL wird nur beim Start
# benoetigt, um ein selbstsigniertes Zertifikat und die htpasswd-Datei zu
# erzeugen, falls sie noch nicht vorhanden sind.
RUN apk upgrade --no-cache \
    && apk add --no-cache openssl

COPY --chmod=755 lab-secrets.sh /docker-entrypoint.d/40-lab-secrets.sh
