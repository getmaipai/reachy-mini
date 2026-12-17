"""Read the robot's health in one SSH session and print one result line.

Usage: python3 scripts/robot/probe.py [ssh-target]   (default pollen@reachy-mini.local)
Key: AGENT_SSH_KEY, else ~/.ssh/id_reachy_mini. Exit 0 on PASS, 1 on FAIL, 2 when the robot cannot be reached.
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import result  # noqa: E402

ENDPOINTS = ["daemon/status", "state/full", "volume/current", "apps/current-app-status"]
REMOTE = "; ".join('echo "@@%s"; curl -s -m5 localhost:8000/api/%s; echo' % (e, e) for e in ENDPOINTS)
WANT = ["daemon=1.16.0", "loop_hz>=48"]


def fetch(target):
    key = os.environ.get("AGENT_SSH_KEY") or os.path.expanduser("~/.ssh/id_reachy_mini")
    cmd = ["ssh", "-o", "ConnectTimeout=8", "-o", "BatchMode=yes"]
    if os.path.exists(key):
        cmd += ["-i", key, "-o", "IdentitiesOnly=yes"]
    cmd += [target, REMOTE]
    start = time.monotonic()
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    return out, time.monotonic() - start


def parse(text):
    docs, name = {}, None
    for ln in text.splitlines():
        if ln.startswith("@@"):
            name = ln[2:]
            docs[name] = ""
        elif name:
            docs[name] += ln
    return docs


def judge(docs):
    """Return (measured, failures) from the four endpoint bodies."""
    measured, failures = [], []
    try:
        status = json.loads(docs["daemon/status"])
        backend = status.get("backend_status") or {}
        version = status.get("version", "?")
        hz = (backend.get("control_loop_stats") or {}).get("mean_control_loop_frequency", 0)
        measured += [("daemon", version), ("loop_hz", round(hz, 1)), ("motors", backend.get("motor_control_mode"))]
        if version != "1.16.0":
            failures.append("daemon=%s" % version)
        if hz < 48:
            failures.append("loop_hz=%.1f" % hz)
    except (KeyError, ValueError):
        failures.append("daemon/status unreadable")
    for name, key in (("state/full", "control_mode"), ("volume/current", "volume")):
        try:
            doc = json.loads(docs[name])
            if key not in doc:
                failures.append("%s lacks %s" % (name, key))
            elif name == "volume/current":
                measured.append(("volume", doc["volume"]))
        except (KeyError, ValueError):
            failures.append("%s unreadable" % name)
    if "apps/current-app-status" not in docs:
        failures.append("apps/current-app-status missing")
    return measured, failures


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "pollen@reachy-mini.local"
    try:
        out, took = fetch(target)
    except (subprocess.TimeoutExpired, OSError) as exc:
        print("FAIL robot unreachable (%s). Check power, Wi-Fi and the SSH key (AGENT_SSH_KEY)." % exc)
        return 2
    if out.returncode != 0:
        print("FAIL robot unreachable: %s Check power, Wi-Fi and the SSH key (AGENT_SSH_KEY)." % out.stderr.strip()[:120])
        return 2
    measured, failures = judge(parse(out.stdout))
    measured.append(("ssh_s", round(took, 1)))
    text = result.line("FAIL" if failures else "PASS", "robot", 1, "none", "agent", measured, WANT)
    result.record(text if not failures else text + " first_fail=" + failures[0], "robot")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
