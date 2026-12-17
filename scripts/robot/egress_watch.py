"""Count outside peers and show owning processes, sampled over one SSH session.

Usage: python3 scripts/robot/egress_watch.py SECONDS [ssh-target]
Prints `non_lan=<count> peers=<list> owners=<process names>`; exit 0 when the robot answered, 2 when it did not.
Only ESTAB and SYN-SENT sockets count (only ESTAB when EGRESS_ESTAB_ONLY=1: the guard proof, where dropped attempts must not count as connections): a CLOSE-WAIT socket is the other side's old close and carries nothing.
"""
import ipaddress
import os
import subprocess
import sys


def is_lan(addr):
    addr = addr.split("%")[0].strip("[]")
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return True
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast


def peers_from_ss(text):
    """Distinct non-LAN peers in `ss -tn` output (ESTAB or SYN-SENT only)."""
    found = set()
    for line in text.splitlines():
        cols = line.split()
        if len(cols) < 5 or cols[0] not in (("ESTAB",) if os.environ.get("EGRESS_ESTAB_ONLY") else ("ESTAB", "SYN-SENT")):
            continue
        peer = cols[4].rsplit(":", 1)[0]
        if not is_lan(peer):
            found.add(peer.strip("[]"))
    return sorted(found)


def acked_by_peer(text):
    """{peer: bytes_acked} for non-LAN established sockets in `ss -tin` output (a socket line, then its detail line)."""
    out, peer = {}, None
    for line in text.splitlines():
        cols = line.split()
        if cols and cols[0] == "ESTAB" and len(cols) >= 5:
            host = cols[4].rsplit(":", 1)[0].strip("[]")
            peer = None if is_lan(host) else host + ":" + cols[4].rsplit(":", 1)[1] + "@" + cols[3]
        elif peer and "bytes_acked:" in line:
            out[peer] = int(line.split("bytes_acked:")[1].split()[0])
            peer = None
    return out


def leaks(first, last):
    """Peers whose acknowledged byte count grew between two samples: real traffic got through. Idle or stale sockets do not count."""
    a, b = acked_by_peer(first), acked_by_peer(last)
    return sorted(p.split("@")[0] for p, n in b.items() if p in a and n > a[p])


def main_acked(argv):
    secs = int(argv[1])
    target = argv[2] if len(argv) > 2 else "pollen@reachy-mini.local"
    key = os.environ.get("AGENT_SSH_KEY") or os.path.expanduser("~/.ssh/id_reachy_mini")
    cmd = ["ssh", "-o", "ConnectTimeout=8", "-o", "BatchMode=yes"]
    if os.path.exists(key):
        cmd += ["-i", key, "-o", "IdentitiesOnly=yes"]
    remote = "ss -tin; echo ====; sleep %d; ss -tin" % secs
    try:
        out = subprocess.run(cmd + [target, remote], capture_output=True, text=True, timeout=secs + 60)
    except (subprocess.TimeoutExpired, OSError):
        print("FAIL robot unreachable. Check power, Wi-Fi and the SSH key (AGENT_SSH_KEY).")
        return 2
    if "====" not in out.stdout:
        print("FAIL robot unreachable: " + out.stderr.strip()[:120])
        return 2
    first, last = out.stdout.split("====", 1)
    got = leaks(first, last)
    print("non_lan=%d peers=%s" % (len(got), ",".join(got) or "-"))
    return 0


def main(argv):
    if os.environ.get("EGRESS_ACKED"):
        return main_acked(argv)
    secs = int(argv[1])
    target = argv[2] if len(argv) > 2 else "pollen@reachy-mini.local"
    key = os.environ.get("AGENT_SSH_KEY") or os.path.expanduser("~/.ssh/id_reachy_mini")
    cmd = ["ssh", "-o", "ConnectTimeout=8", "-o", "BatchMode=yes"]
    if os.path.exists(key):
        cmd += ["-i", key, "-o", "IdentitiesOnly=yes"]
    remote = "for i in $(seq %d); do ss -tnp; sleep 1; done" % secs
    try:
        out = subprocess.run(cmd + [target, remote], capture_output=True, text=True, timeout=secs + 60)
    except (subprocess.TimeoutExpired, OSError):
        print("FAIL robot unreachable. Check power, Wi-Fi and the SSH key (AGENT_SSH_KEY).")
        return 2
    if out.returncode != 0 and not out.stdout:
        print("FAIL robot unreachable: " + out.stderr.strip()[:120])
        return 2
    peers = peers_from_ss(out.stdout)
    owners = sorted({part.split('"')[1] for line in out.stdout.splitlines() if any(p in line for p in peers) for part in line.split('users:(')[1:] if '"' in part})
    print("non_lan=%d peers=%s owners=%s" % (len(peers), ",".join(peers) or "-", ",".join(owners) or "-"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
