FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update \
    && apt-get -y upgrade \
    && rm -rf /var/lib/apt/lists/*

COPY app.py .

RUN useradd --system --no-create-home appuser \
    && python -m pip uninstall -y setuptools wheel pip
USER appuser

EXPOSE 8080
CMD ["python", "app.py"]
