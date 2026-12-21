import pytest

from api import db


@pytest.fixture
def conn():
    """A fresh in-memory database with the schema loaded, closed after each test."""
    c = db.connect(":memory:")
    db.init_schema(c)
    yield c
    c.close()


@pytest.fixture
def run_id(conn):
    """A run to attach hops to (hops need an existing run because of the foreign key)."""
    return db.insert_run(conn, "example.com", "203.0.113.10", 33456, 33434)
