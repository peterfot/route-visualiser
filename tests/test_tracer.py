"""Tests for tracer.traceroute.trace(), using simulated ICMP replies.

Scapy's sr() is replaced with a fake, so no packets are sent and no root is needed.
"""

from types import SimpleNamespace

import pytest

pytest.importorskip("scapy")  # scapy is an optional dependency (the "probe" extra)

from scapy.all import ICMP, IP, UDP
from scapy.layers.inet import IPerror, UDPerror

from tracer import traceroute

DST = "203.0.113.10"
SPORT, DPORT = 33456, 33434

# ICMP (type, code)
TIME_EXCEEDED = (11, 0)
PORT_UNREACHABLE = (3, 3)
PROHIBITED = (3, 13)
PARAMETER_PROBLEM = (12, 0)


@pytest.fixture
def network(monkeypatch):
    """A simulated path: fill `replies` with {ttl: (source_ip, (type, code))}.

    A TTL that isn't listed gets no reply. Every probe sent is recorded in `sent`.
    """
    net = SimpleNamespace(replies={}, sent=[])

    def fake_sr(probe, *args, **kwargs):
        net.sent.append(probe)
        if probe[IP].ttl not in net.replies:
            return [], [probe]
        src, (icmp_type, icmp_code) = net.replies[probe[IP].ttl]
        reply = IP(src=src) / ICMP(type=icmp_type, code=icmp_code)
        probe.sent_time, reply.time = 100.0, 100.010  # 10 ms round trip
        return [(probe, reply)], []

    monkeypatch.setattr(traceroute, "sr", fake_sr)
    monkeypatch.setattr("time.sleep", lambda seconds: None)  # pauses between probes are skipped
    return net


def run_trace(max_hops=6):
    return list(traceroute.trace(DST, SPORT, DPORT, max_hops=max_hops))


def summary(hops):
    return [(hop["ttl"], hop["ip"], hop["reached"]) for hop in hops]


def test_normal_path_with_a_silent_router(network):
    network.replies = {
        1: ("192.0.2.1", TIME_EXCEEDED),
        3: ("192.0.2.3", TIME_EXCEEDED),
        4: (DST, PORT_UNREACHABLE),
        5: (DST, PORT_UNREACHABLE),  # must never be probed
    }

    assert summary(run_trace()) == [
        (1, "192.0.2.1", False),
        (2, None, False),
        (3, "192.0.2.3", False),
        (4, DST, True),
    ]
    assert len(network.sent) == 4  # stops probing once the destination answers


def test_destination_replying_from_another_address_counts_as_reached(network):
    network.replies = {
        1: ("192.0.2.1", TIME_EXCEEDED),
        2: ("203.0.113.99", PORT_UNREACHABLE),
    }

    assert summary(run_trace()) == [(1, "192.0.2.1", False), (2, "203.0.113.99", True)]


def test_firewall_on_the_way_stops_the_trace_without_reaching(network):
    network.replies = {
        1: ("192.0.2.1", TIME_EXCEEDED),
        2: ("192.0.2.2", PROHIBITED),
    }

    assert summary(run_trace()) == [(1, "192.0.2.1", False), (2, "192.0.2.2", False)]


def test_any_reply_from_the_destination_counts_as_reached(network):
    network.replies = {
        1: ("192.0.2.1", TIME_EXCEEDED),
        2: (DST, PROHIBITED),
    }

    assert summary(run_trace()) == [(1, "192.0.2.1", False), (2, DST, True)]


def test_silent_destination_runs_to_max_hops(network):
    network.replies = {1: ("192.0.2.1", TIME_EXCEEDED)}

    hops = run_trace(max_hops=4)

    assert [hop["ttl"] for hop in hops] == [1, 2, 3, 4]
    assert not any(hop["reached"] for hop in hops)


def test_unusual_icmp_reply_is_recorded_not_skipped(network):
    network.replies = {
        1: ("192.0.2.1", TIME_EXCEEDED),
        2: ("192.0.2.2", PARAMETER_PROBLEM),
        3: (DST, PORT_UNREACHABLE),
    }

    assert summary(run_trace()) == [
        (1, "192.0.2.1", False),
        (2, "192.0.2.2", False),
        (3, DST, True),
    ]


def test_rtt_is_in_milliseconds_and_none_without_a_reply(network):
    network.replies = {1: ("192.0.2.1", TIME_EXCEEDED)}

    answered, silent = run_trace(max_hops=2)

    assert answered["rtt"] == pytest.approx(10.0)
    assert silent["rtt"] is None


def test_every_probe_uses_the_same_flow(network):
    """Paris traceroute: the ports must not change, or ECMP may switch paths mid-trace."""
    run_trace(max_hops=5)

    flows = {(p[IP].dst, p[UDP].sport, p[UDP].dport) for p in network.sent}

    assert flows == {(DST, SPORT, DPORT)}


# --- matching replies to probes ----------------------------------------------

def icmp_error_for(probe, src="192.0.2.4", icmp=TIME_EXCEEDED):
    """The ICMP error a router would send about `probe`, quoting its headers."""
    ip, udp = probe[IP], probe[UDP]
    return IP(bytes(
        IP(src=src, dst=ip.src)
        / ICMP(type=icmp[0], code=icmp[1])
        / IPerror(src=ip.src, dst=ip.dst, id=ip.id, ttl=1, proto=17)
        / UDPerror(sport=udp.sport, dport=udp.dport)
    ))


def scapy_accepts(reply, probe):
    """The check sr() makes to decide whether `reply` answers `probe`."""
    return reply.hashret() == probe.hashret() and bool(reply.answers(probe))


def test_each_probe_accepts_its_own_reply(network):
    run_trace(max_hops=30)

    for probe in network.sent:
        assert scapy_accepts(icmp_error_for(probe), probe)
        assert scapy_accepts(icmp_error_for(probe, DST, PORT_UNREACHABLE), probe)


def test_late_reply_is_not_matched_to_another_probe(network):
    """A late answer to TTL 4 must not be recorded as the router at TTL 5."""
    run_trace(max_hops=30)

    mismatched = [
        (late.ttl, waiting.ttl)
        for late in network.sent
        for waiting in network.sent
        if late is not waiting and scapy_accepts(icmp_error_for(late), waiting)
    ]

    assert mismatched == []
