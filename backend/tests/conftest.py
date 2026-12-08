"""Test fixtures.

PostgreSQL is not available in every environment, so the API tests run the real
Flask app against SQLite (db.py supports it for testing only). The PostgreSQL
schema file is translated on the fly so the same schema is exercised.
"""
import os
import re
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, ROOT)

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(_tmp, "test.db")
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-unit-tests-only"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"


def pg_to_sqlite(sql: str) -> str:
    sql = re.sub(r"\bSERIAL PRIMARY KEY\b", "INTEGER PRIMARY KEY AUTOINCREMENT", sql)
    sql = re.sub(r"NUMERIC\(\d+,\d+\)", "REAL", sql)
    sql = sql.replace("TIMESTAMPTZ", "TEXT").replace("DEFAULT NOW()", "DEFAULT CURRENT_TIMESTAMP")
    return sql


@pytest.fixture()
def client():
    import db
    from config import Config

    path = Config.DATABASE_URL.replace("sqlite:///", "")
    if os.path.exists(path):
        os.remove(path)
    with open(os.path.join(ROOT, "database", "schema.sql"), encoding="utf-8") as fh:
        db.run_script(pg_to_sqlite(fh.read()))
    from app import create_app

    return create_app().test_client()


def register(client, email="alice@example.com", name="Alice", password="Secret123"):
    res = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    assert res.status_code == 201, res.get_json()
    token = res.get_json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def auth(client):
    return register(client)
