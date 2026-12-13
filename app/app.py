"""Flask-Anwendung des Docker-Monitoring-Labors.

Speichert jeden Seitenaufruf in MySQL und stellt Prometheus-Metriken
unter /metrics bereit.
"""

import os

import pymysql
from flask import Flask, Response, render_template, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest

app = Flask(__name__)

DB_HOST = os.getenv("DB_HOST", "mysql")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME", "monitoring_lab")
DB_USER = os.getenv("DB_USER", "appuser")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

REQUESTS_TOTAL = Counter(
    "app_http_requests_total",
    "Anzahl der HTTP-Anfragen",
    ["method", "path", "status"],
)
DB_UP = Gauge("app_db_up", "Datenbank erreichbar (1 = ja, 0 = nein)")
VISITS_TOTAL = Gauge("app_visits_total", "Anzahl gespeicherter Besuche")

_schema_ready = False


def connect():
    """Oeffnet eine neue Datenbankverbindung mit kurzen Timeouts."""
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        connect_timeout=3,
        read_timeout=3,
        write_timeout=3,
        autocommit=True,
        cursorclass=pymysql.cursors.DictCursor,
    )


def ensure_schema():
    """Legt die Tabelle beim ersten Aufruf an (idempotent)."""
    global _schema_ready
    if _schema_ready:
        return True
    try:
        with connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS visits (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    visited_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    path VARCHAR(120) NOT NULL DEFAULT '/'
                )
                """
            )
            cur.execute("SELECT COUNT(*) AS total FROM visits")
            VISITS_TOTAL.set(cur.fetchone()["total"])
        _schema_ready = True
    except pymysql.MySQLError:
        _schema_ready = False
    return _schema_ready


@app.before_request
def _before_request():
    ensure_schema()


@app.after_request
def _after_request(response):
    REQUESTS_TOTAL.labels(request.method, request.path, str(response.status_code)).inc()
    return response


@app.get("/")
def index():
    try:
        with connect() as conn, conn.cursor() as cur:
            cur.execute("INSERT INTO visits (path) VALUES (%s)", ("/",))
            cur.execute("SELECT COUNT(*) AS total FROM visits")
            total = cur.fetchone()["total"]
            cur.execute("SELECT visited_at FROM visits ORDER BY id DESC LIMIT 5")
            recent = [
                row["visited_at"].strftime("%d.%m.%Y %H:%M:%S")
                for row in cur.fetchall()
            ]
        DB_UP.set(1)
        VISITS_TOTAL.set(total)
        return render_template(
            "index.html", total=total, recent=recent, db_ok=True, error=None
        )
    except pymysql.MySQLError as exc:
        DB_UP.set(0)
        return (
            render_template(
                "index.html", total=None, recent=[], db_ok=False, error=str(exc)
            ),
            200,
        )


@app.get("/healthz")
def healthz():
    try:
        with connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1")
        DB_UP.set(1)
        return {"status": "ok", "database": "reachable"}
    except pymysql.MySQLError:
        DB_UP.set(0)
        return {"status": "error", "database": "unreachable"}, 503


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
