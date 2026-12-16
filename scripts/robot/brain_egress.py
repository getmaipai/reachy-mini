"""List the outside-the-home connections of the model processes on this computer (macOS and Linux, through lsof).

Usage: python3 brain_egress.py [process-name-fragment ...]   (default: llama-server moonshine piper)
Prints `non_lan=<n> peers=<list>`. A LAN, loopback, link-local or multicast peer is not counted.
"""
import ipaddress
import subprocess
import sys

DEFAULT = ["llama-server", "moonshine", "piper"]


def is_lan(addr):
    addr = addr.split("%")[0].strip("[]")
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return True
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast


def peers_from_lsof(text):
    """Peers in `lsof -i -n -P` lines of the form `NAME 192.0.2.1:50000->203.0.113.9:443 (ESTABLISHED)`."""
    found = set()
    for line in text.splitlines():
        if "->" not in line or "ESTABLISHED" not in line and "SYN_SENT" not in line:
            continue
        peer = line.split("->", 1)[1].split()[0].rsplit(":", 1)[0]
        if not is_lan(peer):
            found.add(peer.strip("[]"))
    return sorted(found)


def non_lan_peers(fragments=None):
    peers = set()
    for frag in fragments or DEFAULT:
        pids = subprocess.run(["pgrep", "-f", frag], capture_output=True, text=True).stdout.split()
        if not pids:
            continue
        out = subprocess.run(["lsof", "-i", "-n", "-P", "-a", "-p", ",".join(pids)], capture_output=True, text=True).stdout
        peers |= set(peers_from_lsof(out))
    return sorted(peers)


if __name__ == "__main__":
    found = non_lan_peers(sys.argv[1:] or None)
    print("non_lan=%d peers=%s" % (len(found), ",".join(found) or "-"))
