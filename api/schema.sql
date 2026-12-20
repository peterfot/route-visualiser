CREATE TABLE IF NOT EXISTS runs ( -- Traceroute instances / runs
    id INTEGER PRIMARY KEY,
    target_name TEXT NOT NULL, --Name of target node
    target_ip TEXT NOT NULL, --Resolved IP address of target
    started_at TEXT NOT NULL, --Initial node run began from
    arrived INTEGER DEFAULT 0, --Whether target was reached
    s_port INTEGER, --Source port
    d_port INTEGER --Destination port
);


CREATE TABLE IF NOT EXISTS hops (  --Hops in the runs
    run_id INTEGER NOT NULL REFERENCES runs(id), --FK to runs table
    probe INTEGER NOT NULL DEFAULT 0, --Which of the probes made this hop
    ttl INTEGER NOT NULL, --Time-to-live when this hop occured
    ip TEXT, --IP of hop destination
    rtt_ms REAL, --Round trip time in milliseconds
    PRIMARY KEY(run_id, ttl, probe) 
);

CREATE TABLE IF NOT EXISTS nodes (
    ip TEXT PRIMARY KEY NOT NULL,
    rdns TEXT, --Reverse DNS name
    asn INTEGER, --AS number
    as_name TEXT, --AS name
    lat REAL, --geo latitude
    lon REAL, --geo longitude
    geo_source TEXT, --source of geo information
    geo_confidence TEXT CHECK (geo_confidence IN ('high', 'medium', 'low')) --confidence in the geo information

);

CREATE INDEX IF NOT EXISTS hop_ip_index ON hops(ip); --index on ip, makes searching by ip more efficient.