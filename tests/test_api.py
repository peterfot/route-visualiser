"""Tests for the FastAPI app. Each test points the app at a temporary database via $ROUTES_DB."""

from fastapi.testclient import TestClient

from api import db
from api.api_main import app


def test_startup_creates_database_and_schema(tmp_path, monkeypatch):
    path = tmp_path / "data" / "routes.db"  # parent folder doesn't exist yet
    monkeypatch.setenv("ROUTES_DB", str(path))

    with TestClient(app) as client:  # `with` runs the lifespan startup
        assert client.get("/").status_code == 200

    conn = db.connect(path)
    names = {row["name"] for row in conn.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")}
    conn.close()
    assert {"runs", "hops", "nodes"} <= names


def test_startup_keeps_existing_data(tmp_path, monkeypatch):
    path = tmp_path / "routes.db"
    monkeypatch.setenv("ROUTES_DB", str(path))
    conn = db.connect(path)
    db.init_schema(conn)
    run_id = db.insert_run(conn, "example.com", "203.0.113.10", 33456, 33434)
    conn.close()

    with TestClient(app):
        pass

    conn = db.connect(path)
    assert db.get_run(conn, run_id) is not None
    conn.close()
