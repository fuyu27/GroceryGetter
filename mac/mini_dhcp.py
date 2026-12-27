#!/usr/bin/env python3
"""Tiny DHCP server for the MBot Ethernet cable ONLY (no Internet Sharing needed).

Hands out 192.168.2.2 to whatever asks on the given interface (default en7),
so the Pi's eth0 comes up again. The socket is pinned to that interface with
IP_BOUND_IF, so it never answers on Wi-Fi / the school network.

  sudo ifconfig en7 alias 192.168.2.1 255.255.255.0   # Mac side of the cable
  sudo python3 mini_dhcp.py [en7]                    # leave running; Ctrl-C to stop
"""
import socket
import struct
import sys

IFACE = sys.argv[1] if len(sys.argv) > 1 else "en7"
SERVER, CLIENT, MASK = "192.168.2.1", "192.168.2.2", "255.255.255.0"
IP_BOUND_IF = 25  # macOS
ip = socket.inet_aton

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
s.setsockopt(socket.IPPROTO_IP, IP_BOUND_IF, socket.if_nametoindex(IFACE))
s.bind(("0.0.0.0", 67))
print(f"DHCP on {IFACE}: offering {CLIENT} (server {SERVER}). Waiting for the Pi...")


def options(pkt):
    i, out = 240, {}
    while i < len(pkt) and pkt[i] != 255:
        if pkt[i] == 0:
            i += 1
            continue
        out[pkt[i]] = pkt[i + 2:i + 2 + pkt[i + 1]]
        i += 2 + pkt[i + 1]
    return out


while True:
    pkt, _ = s.recvfrom(2048)
    if len(pkt) < 240 or pkt[0] != 1 or pkt[236:240] != b"\x63\x82\x53\x63":
        continue
    opts = options(pkt)
    kind = opts.get(53, b"\x00")[0]
    if kind not in (1, 3):  # DISCOVER, REQUEST
        continue
    reply_type = 2 if kind == 1 else 5  # OFFER, ACK
    xid, flags, chaddr = pkt[4:8], pkt[10:12], pkt[28:44]
    mac = ":".join(f"{b:02x}" for b in chaddr[:6])
    out = struct.pack("!BBBB", 2, 1, 6, 0) + xid + b"\x00\x00" + flags
    out += b"\x00" * 4 + ip(CLIENT) + ip(SERVER) + b"\x00" * 4 + chaddr
    out += b"\x00" * 192 + b"\x63\x82\x53\x63"
    out += bytes([53, 1, reply_type]) + bytes([54, 4]) + ip(SERVER)
    out += bytes([51, 4]) + struct.pack("!I", 86400) + bytes([1, 4]) + ip(MASK)
    out += bytes([255])
    s.sendto(out, ("255.255.255.255", 68))
    print(f"{'OFFER' if reply_type == 2 else 'ACK  '} {CLIENT} -> {mac}")
