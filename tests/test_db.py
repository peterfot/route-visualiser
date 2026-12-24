"""Tests for api/db.py, run against an in-memory SQLite database (no root needed)."""

import sqlite3
from datetime import datetime, timezone

import pytest

from api import db


# --- connect / init_schema ---------------------------------------------------

def test_init_schema_creates_tables_and_index():
    conn = db.connect(":memory:")
    db.init_schema(conn)

    names = {row["name"] for row in conn.execute("SELECT name FROM sqlite_schema")}

    assert {"runs", "hops", "nodes", "hop_ip_index"} <= names


def test_init_schema_can_run_twice():
    conn = db.connect(":memory:")
    db.init_schema(conn)
    db.init_schema(conn)  # fails if a CREATE is missing IF NOT EXISTS


def test_connect_enables_foreign_keys(conn):
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


# --- runs --------------------------------------------------------------------

def test_insert_run_stores_fields(conn):
    run_id = db.insert_run(conn, "example.com", "203.0.113.10", 33456, 33434)

    run = db.get_run(conn, run_id)

    assert run["target_name"] == "example.com"
    assert run["target_ip"] == "203.0.113.10"
    assert run["s_port"] == 33456
    assert run["d_port"] == 33434
    assert run["arrived"] == 0  # schema default until finish_run


def test_insert_run_returns_new_id_each_time(conn):
    first = db.insert_run(conn, "a.example", "192.0.2.1", 33456, 33434)
    second = db.insert_run(conn, "b.example", "192.0.2.2", 33456, 33434)

    assert first != second


def test_insert_run_records_utc_start_time(conn):
    run_id = db.insert_run(conn, "example.com", "203.0.113.10", 33456, 33434)

    started = datetime.fromisoformat(db.get_run(conn, run_id)["started_at"])

    assert started.utcoffset().total_seconds() == 0
    assert abs((datetime.now(timezone.utc) - started).total_seconds()) < 60


@pytest.mark.parametrize("arrived", [1, 0])
def test_finish_run_sets_arrived(conn, run_id, arrived):
    db.finish_run(conn, run_id, arrived)

    assert db.get_run(conn, run_id)["arrived"] == arrived


def test_get_run_missing_returns_none(conn):
    assert db.get_run(conn, 999) is None


# --- hops --------------------------------------------------------------------

def test_insert_hop_round_trip(conn, run_id):
    db.insert_hop(conn, run_id, 1, "192.168.1.1", 2.1)

    [hop] = db.get_hops(conn, run_id)

    assert hop["ttl"] == 1
    assert hop["ip"] == "192.168.1.1"
    assert hop["rtt_ms"] == pytest.approx(2.1)
    assert hop["probe"] == 0  # default


def test_star_hop_stored_as_null(conn, run_id):
    db.insert_hop(conn, run_id, 3, None, None)

    [hop] = db.get_hops(conn, run_id)

    assert hop["ip"] is None
    assert hop["rtt_ms"] is None


def test_get_hops_ordered_by_ttl(conn, run_id):
    for ttl in (3, 1, 2):
        db.insert_hop(conn, run_id, ttl, f"192.0.2.{ttl}", float(ttl))

    assert [hop["ttl"] for hop in db.get_hops(conn, run_id)] == [1, 2, 3]


def test_get_hops_only_returns_that_run(conn, run_id):
    other = db.insert_run(conn, "other.example", "192.0.2.99", 33456, 33434)
    db.insert_hop(conn, run_id, 1, "192.0.2.1", 1.0)
    db.insert_hop(conn, other, 1, "198.51.100.1", 1.0)

    assert [hop["ip"] for hop in db.get_hops(conn, run_id)] == ["192.0.2.1"]


def test_get_hops_missing_run_returns_empty(conn):
    assert db.get_hops(conn, 999) == []


def test_multiple_probes_per_ttl_allowed(conn, run_id):
    db.insert_hop(conn, run_id, 1, "192.0.2.1", 1.0, probe=0)
    db.insert_hop(conn, run_id, 1, "192.0.2.1", 1.2, probe=1)

    assert [hop["probe"] for hop in db.get_hops(conn, run_id)] == [0, 1]


def test_duplicate_hop_rejected(conn, run_id):
    db.insert_hop(conn, run_id, 1, "192.0.2.1", 1.0)

    with pytest.raises(sqlite3.IntegrityError):
        db.insert_hop(conn, run_id, 1, "192.0.2.1", 1.0)


def test_hop_for_missing_run_rejected(conn):
    with pytest.raises(sqlite3.IntegrityError):
        db.insert_hop(conn, 999, 1, "192.0.2.1", 1.0)


# --- persistence -------------------------------------------------------------

def test_data_survives_reconnect(tmp_path):
    """Catches a missing commit(): uncommitted rows vanish when the connection closes."""
    path = tmp_path / "routes.db"

    conn = db.connect(path)
    db.init_schema(conn)
    run_id = db.insert_run(conn, "example.com", "203.0.113.10", 33456, 33434)
    db.insert_hop(conn, run_id, 1, "192.168.1.1", 2.1)
    db.finish_run(conn, run_id, 1)
    conn.close()

    conn = db.connect(path)
    assert db.get_run(conn, run_id)["arrived"] == 1
    assert len(db.get_hops(conn, run_id)) == 1
    conn.close()


def test_get_all_hops_is_in_path_order_with_each_runs_target(conn):
    first = db.insert_run(conn, "a.com", "1.1.1.1", 33456, 33434)
    second = db.insert_run(conn, "b.com", "2.2.2.2", 33456, 33434)
    # Inserted out of order on purpose.
    db.insert_hop(conn, second, 1, "192.168.0.1", 1.0)
    db.insert_hop(conn, first, 2, None, None)
    db.insert_hop(conn, first, 1, "192.168.0.1", 1.0)

    rows = [tuple(row) for row in db.get_all_hops(conn)]

    assert rows == [
        (first, "1.1.1.1", 1, "192.168.0.1"),
        (first, "1.1.1.1", 2, None),
        (second, "2.2.2.2", 1, "192.168.0.1"),
    ]
