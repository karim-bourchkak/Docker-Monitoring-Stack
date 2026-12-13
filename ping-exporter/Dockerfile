FROM python:3.11.9-alpine AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/exporter

RUN apk add --no-cache iputils libcap \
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

USER exporter
EXPOSE 9101

CMD ["python", "exporter.py"]
