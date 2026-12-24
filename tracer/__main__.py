from api import db
from tracer import traceroute
import sys
import socket
conn = db.connect("data/routes.db") #init connection to db

db.init_schema(conn)

if len(sys.argv) > 2 :
    print("Too many arguments. Usage: sudo .venv/bin/python -m tracer <host>")
    sys.exit(1)
elif len(sys.argv) < 2: 
    dest = "example.com"
else: 
    dest = sys.argv[1]

dest_ip = socket.gethostbyname(dest)
s_port = 33456
d_port = 33434

run_id = db.insert_run(conn, dest, dest_ip, s_port, d_port)

for hop in traceroute.trace(dest_ip, s_port, d_port):
    db.insert_hop(conn, run_id, hop['ttl'], hop['ip'], hop['rtt'])
    print(hop)

if hop['reached'] == True:
    db.finish_run(conn, run_id, 1)
else:
    db.finish_run(conn, run_id, 0)