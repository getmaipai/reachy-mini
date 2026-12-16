"""The robot finds the brain computer again after its address changes (Slice 25).

The brain computer sends one small UDP multicast datagram every few seconds:
``MAIPAI-BRAIN/1 <ip> <port> <instance-id>``. The robot listens, remembers the
address, and reports three events: ``lost`` (nothing heard for a while),
``found`` (heard again after a loss) and ``repoint`` (the address changed while
healthy). Standard library only, and every interval uses a monotonic clock
because the robot has no clock battery.
"""
import ipaddress
import socket
import time
from collections import namedtuple

GROUP = "239.255.77.80"
PORT = 47780
MAGIC = "MAIPAI-BRAIN/1"
Announcement = namedtuple("Announcement", "ip port instance")


def parse_announcement(data):
    """Return an Announcement, or None for anything that is not a well-formed announcement. Never raises."""
    try:
        parts = data.decode("ascii").strip().split(" ")
        if len(parts) != 4 or parts[0] != MAGIC:
            return None
        ip = str(ipaddress.ip_address(parts[1]))
        port = int(parts[2])
        if not 1 <= port <= 65535 or not parts[3] or len(parts[3]) > 64 or not parts[3].isprintable():
            return None
        return Announcement(ip, port, parts[3])
    except (UnicodeDecodeError, ValueError, AttributeError):
        return None


def make_announcement(ip, port, instance):
    return f"{MAGIC} {ip} {port} {instance}".encode("ascii")


class Rediscovery:
    """Tracks the brain address. Call on_announcement for each datagram and tick() about every 10 s."""

    def __init__(self, now=time.monotonic, lost_after=30.0):
        self.now = now
        self.lost_after = lost_after
        self.instance = None
        self.address = None          # (ip, port) in use
        self.last_heard = now()
        self.lost = False
        self._pending = []

    def pair(self, instance):
        self.instance = instance

    def on_announcement(self, ann):
        if ann is None or (self.instance and ann.instance != self.instance):
            return
        self.last_heard = self.now()
        new = (ann.ip, ann.port)
        if self.lost:
            self.lost = False
            self.address = new
            self._pending.append(("found", ann.ip, ann.port))
        elif self.address != new:
            first = self.address is None
            self.address = new
            if not first:
                self._pending.append(("repoint", ann.ip, ann.port))

    def tick(self):
        events, self._pending = self._pending, []
        if not self.lost and self.address is not None and self.now() - self.last_heard >= self.lost_after:
            self.lost = True
            events.append(("lost",))
        return events


def send_announcement(sock, ip, port, instance):
    sock.sendto(make_announcement(ip, port, instance), (GROUP, PORT))


def listen_once(sock, rediscovery):
    """Read one datagram if one is waiting (the socket has a short timeout); returns True when it was an announcement."""
    try:
        data, _ = sock.recvfrom(256)
    except (socket.timeout, BlockingIOError, OSError):
        return False
    ann = parse_announcement(data)
    rediscovery.on_announcement(ann)
    return ann is not None
