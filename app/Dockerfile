FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34 AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

WORKDIR /app

# Sicherheitsupdates der Basis-Distribution einspielen (Trivy-Scan in der CI).
RUN apt-get update \
    && apt-get -y upgrade \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./
COPY templates ./templates

# --- Teststufe: wird mit "docker build --target test" ausgefuehrt -------------
FROM base AS test

USER root
COPY requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY tests ./tests
RUN pytest -q

# --- Laufzeitstufe: schlank, ohne Testabhaengigkeiten, als non-root ----------
FROM base AS runtime

# pip, setuptools und wheel werden zur Laufzeit nicht gebraucht. Das Entfernen
# verkleinert die Angriffsfläche und beseitigt die vom Scan gemeldeten
# Schwachstellen in den mitgelieferten Paketwerkzeugen.
RUN python -m pip uninstall -y setuptools wheel pip

RUN groupadd --system app \
    && useradd --system --gid app --no-create-home app

USER app
EXPOSE 5000

HEALTHCHECK --interval=15s --timeout=5s --start-period=25s --retries=3 \
    CMD python -c "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5000/healthz', timeout=3).status == 200 else 1)"

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "--access-logfile", "-", "app:app"]
