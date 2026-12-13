FROM python:3.11.9-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py .

RUN useradd --system --no-create-home appuser
USER appuser

EXPOSE 8080
CMD ["python", "app.py"]
