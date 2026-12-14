FROM python:3.11-alpine@sha256:da9a76d02c65b0c36a747267b4fb1947b7809e36fb777451979671f624980db2 AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/exporter

RUN apk upgrade --no-cache \
    && apk add --no-cache iputils libcap \
    && setcap cap_net_raw+ep /bin/ping \
    && adduser -D -H exporter \
    && mkdir -p /exporter \
    && chown exporter:exporter /exporter

WORKDIR /exporter

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY exporter.py ./

# --- Teststufe: "docker build --target test" --------------------------------
FROM base AS test

USER root
RUN pip install --no-cache-dir pytest==8.3.3
COPY tests ./tests
RUN pytest -q

# --- Laufzeitstufe ----------------------------------------------------------
FROM base AS runtime

# Paketwerkzeuge zur Laufzeit entfernen (siehe App-Image).
USER root
RUN python -m pip uninstall -y setuptools wheel pip
USER exporter

EXPOSE 9101

CMD ["python", "exporter.py"]
