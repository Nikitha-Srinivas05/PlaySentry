import json
import socket

HOST, PORT = "127.0.0.1", 9000

with socket.create_connection((HOST, PORT), timeout=5) as sock:
    f = sock.makefile("rw", encoding="utf-8", newline="\n")

    def send(msg):
        f.write(json.dumps(msg) + "\n")
        f.flush()
        print(msg["type"], "->", json.loads(f.readline()))

    send({"type": "move", "x": 10, "y": 10})  # before login: should be refused
    send({"type": "login", "username": "shadowfox", "password": "wrong", "ip": "198.51.100.50"})
    send({"type": "login", "username": "shadowfox", "password": "lab-pass-1", "ip": "198.51.100.50"})
    send({"type": "move", "x": 520, "y": 480})
    send({"type": "action", "action": "shoot"})