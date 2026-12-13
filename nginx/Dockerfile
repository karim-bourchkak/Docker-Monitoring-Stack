FROM nginx:1.27-alpine

# OpenSSL wird nur beim Start benoetigt, um ein selbstsigniertes Zertifikat und
# die htpasswd-Datei zu erzeugen, falls sie noch nicht vorhanden sind.
RUN apk add --no-cache openssl

COPY lab-secrets.sh /docker-entrypoint.d/40-lab-secrets.sh
RUN chmod +x /docker-entrypoint.d/40-lab-secrets.sh
