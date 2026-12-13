import datetime

import pymysql
import pytest

import app as app_module


class FakeCursor:
    def __init__(self, total=3, recent=None):
        self.total = total
        self.recent = recent or [datetime.datetime(2026, 12, 12, 10, 0, 0)]
        self.last_sql = ""

    def execute(self, sql, params=None):
        self.last_sql = " ".join(sql.split())

    def fetchone(self):
        return {"total": self.total}

    def fetchall(self):
        return [{"visited_at": value} for value in self.recent]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeConnection:
    def __init__(self, total=3, recent=None):
        self.cursor_instance = FakeCursor(total=total, recent=recent)

    def cursor(self):
        return self.cursor_instance

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def close(self):
        pass


@pytest.fixture(autouse=True)
def reset_schema_flag(monkeypatch):
    monkeypatch.setattr(app_module, "_schema_ready", False)


@pytest.fixture
def client():
    app_module.app.config.update(TESTING=True)
    return app_module.app.test_client()


def test_index_zeigt_besuchszaehler(client, monkeypatch):
    monkeypatch.setattr(app_module, "connect", lambda: FakeConnection(total=7))

    response = client.get("/")

    assert response.status_code == 200
    assert "7" in response.get_data(as_text=True)


def test_healthz_meldet_ok(client, monkeypatch):
    monkeypatch.setattr(app_module, "connect", lambda: FakeConnection())

    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_healthz_meldet_datenbankfehler(client, monkeypatch):
    def broken_connection():
        raise pymysql.MySQLError("keine Verbindung")

    monkeypatch.setattr(app_module, "connect", broken_connection)

    response = client.get("/healthz")

    assert response.status_code == 503
    assert response.get_json()["database"] == "unreachable"


def test_metrics_enthaelt_anwendungsmetriken(client, monkeypatch):
    monkeypatch.setattr(app_module, "connect", lambda: FakeConnection())

    response = client.get("/metrics")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "app_http_requests_total" in body
    assert "app_db_up" in body


def test_besuchsmetrik_wird_aus_datenbank_initialisiert(client, monkeypatch):
    app_module.VISITS_TOTAL.set(0)
    monkeypatch.setattr(app_module, "connect", lambda: FakeConnection(total=42))

    response = client.get("/metrics")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "app_visits_total 42.0" in body
