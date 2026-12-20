import sqlite3
from pathlib import Path
from datetime import datetime, timezone


def connect(path): 
    """Establish connection to given path (.db)"""  
    conn = sqlite3.connect(path) #establish connection to db
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row #makes rows behave like dictionaries

    return conn


def init_schema(conn):
    """Initialises the schema for for interaction"""
    text = (Path(__file__).parent / "schema.sql").read_text()
    conn.executescript(text)

def insert_hop(conn, run_id, ttl, ip, rtt_ms, probe=0):
    """Insertion into hops table"""
    conn.execute(
        "INSERT INTO hops (run_id, probe, ttl, ip, rtt_ms) VALUES (?, ?, ?, ?, ?)", 
        (run_id, probe, ttl, ip, rtt_ms),
    )
    conn.commit()
    
def insert_run(conn, target_name, target_ip, s_port, d_port):
    """Insertion into runs table"""
    started_at = datetime.now(timezone.utc).isoformat()
    cur = conn.execute(
        "INSERT INTO runs (target_name, target_ip, started_at, s_port, d_port) VALUES (?, ?, ?, ?, ?)", 
        (target_name, target_ip, started_at, s_port, d_port)
    )
    conn.commit()
    return cur.lastrowid
    
def finish_run(conn, run_id, arrived):
    """Run conclusion handling."""
    conn.execute("UPDATE runs SET arrived = ? WHERE id = ?", (arrived, run_id))
    conn.commit()
    

def get_run(conn, run_id):
    """Retrieve runs data for testing purposes"""
    row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    return row
    

def get_hops(conn, run_id):
    """Retrieve hops data for testing purposes"""
    rows = conn.execute("SELECT * FROM hops WHERE run_id = ? ORDER BY ttl, probe", (run_id,)).fetchall()
    return rows

