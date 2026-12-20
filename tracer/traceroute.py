from scapy.all import IP, UDP, ICMP, sr, conf
import socket

conf.verb = 0

def trace(host, max_hops=30, timeout=2):
    dst = socket.gethostbyname(host)
    for ttl in range(1, max_hops + 1):
        # fixed sport/dport => constant flow hash => ECMP keeps us on one path
        probe = IP(dst=dst, ttl=ttl) / UDP(sport=33456, dport=33434) #IP packet with udp header with fixed ports
        ans, _ = sr(probe, timeout=timeout) #ans = pair of sent_packet and reply_packet in tuple
        if not ans: #no reply: yield a * hop
            yield {"ttl": ttl, "ip": None, "rtt": None}   # the '* * *' case
            continue
        snd, rcv = ans[0]
        yield {"ttl": ttl, "ip": rcv.src, "rtt": (rcv.time - snd.sent_time) * 1000}
        # ICMP type 3 (port unreachable) or reply from dst => reached target
        if rcv.src == dst or (rcv.haslayer(ICMP) and rcv[ICMP].type == 3):
            break

for hop in trace("example.com"):
    print(hop)