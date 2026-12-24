from scapy.all import IP, UDP, ICMP, sr, conf
import time


conf.verb = 0
conf.checkIPID = 1 #checks IP header ID field to sent and reply packets are matched correctly


def trace(dst, s_port, d_port, max_hops=30, timeout=2, sleep=0.075):
    for ttl in range(1, max_hops + 1):
        # fixed sport/dport => constant flow hash => ECMP keeps us on one path
        probe = IP(dst=dst, ttl=ttl, id=ttl) / UDP(sport=s_port, dport = d_port) #IP packet with udp header with fixed ports
        ans, _ = sr(probe, timeout=timeout) #ans = pair of sent_packet and reply_packet in tuple

        if not ans: #no reply: yield a * hop
            yield {"ttl": ttl, "ip": None, "rtt": None, "reached": False}   # the '* * *' case
            continue

        snd, rcv = ans[0]

        if rcv.src == dst: #from destination itself (arrived at destination, no issues)
            yield {"ttl": ttl, "ip": rcv.src, "rtt": (rcv.time - snd.sent_time) * 1000, "reached": True}
            
            break

        elif rcv.haslayer(ICMP) and rcv[ICMP].type == 3: # ICMP type 3
            if rcv[ICMP].code == 3: #code 3 (3/3), port unreachable but reached dst machine
                yield {"ttl": ttl, "ip": rcv.src, "rtt": (rcv.time - snd.sent_time) * 1000, "reached": True}
            else: #any other type 3 code, did not reach dst machine
                yield {"ttl": ttl, "ip": rcv.src, "rtt": (rcv.time - snd.sent_time) * 1000, "reached": False}
            break
        
        else: #any other ICMP type/code, dst machine not reached
            yield {"ttl": ttl, "ip": rcv.src, "rtt": (rcv.time - snd.sent_time) * 1000, "reached": False}
            time.sleep(sleep)
            

            


