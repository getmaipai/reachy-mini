"""Intent: measure how the robot really moves. Plays wake_up, four head-and-body turns and goto_sleep through the daemon, samples the
pose, and prints the peak speed and acceleration of each part, so a speed limit or a smoothing change is proven with numbers.
Usage: copy to the robot and run `python3 robot-motion-measure.py` while it is asleep and nobody is talking to it.
Placement: bot-owned. Upstream: none."""
import json, math, sys, threading, time, urllib.request
API = "http://127.0.0.1:8000"
def get(p, t=2):
    with urllib.request.urlopen(API + p, timeout=t) as r: return json.loads(r.read())
def post(p, body=None, t=40):
    req = urllib.request.Request(API + p, json.dumps(body or {}).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=t) as r: return json.loads(r.read() or b"null")
rows, stop = [], threading.Event()
def sample():
    while not stop.is_set():
        t0 = time.monotonic()
        try:
            s = get("/api/state/full?with_head_pose=true&with_antenna_positions=true&with_body_yaw=true", 1)
            rows.append((time.monotonic(), s["body_yaw"], s["head_pose"]["yaw"], s["head_pose"]["pitch"], s["antennas_position"][0], s["antennas_position"][1]))
        except Exception: pass
        stop.wait(max(0, 0.02 - (time.monotonic() - t0)))
def wait_idle(limit=25):
    t = time.monotonic()
    while time.monotonic() - t < limit:
        time.sleep(0.3)
        if not get("/api/move/running"): return
marks = []
threading.Thread(target=sample, daemon=True).start()
post("/api/motors/set_mode/enabled"); time.sleep(0.5)
marks.append(("wake_up", time.monotonic())); post("/api/move/play/wake_up"); wait_idle(); time.sleep(1)
for name, yaw, dur in (("turn +60 in 2.0s", 60, 2.0), ("turn back in 2.0s", 0, 2.0), ("turn -45 in 1.0s (too fast: governor must cap)", -45, 1.0), ("back in 2s", 0, 2.0)):
    marks.append((name, time.monotonic()))
    post("/api/move/goto", {"head_pose": {"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": 0, "yaw": math.radians(yaw)}, "body_yaw": math.radians(yaw), "duration": dur, "interpolation": "minjerk"})
    wait_idle(); time.sleep(0.8)
marks.append(("goto_sleep", time.monotonic())); post("/api/move/play/goto_sleep"); wait_idle(); time.sleep(1)
marks.append(("end", time.monotonic())); stop.set()
names = ("body_yaw", "head_yaw", "head_pitch", "ant_r", "ant_l")
print("samples", len(rows), "rate Hz", round(len(rows) / (rows[-1][0] - rows[0][0]), 1))
for (name, t0), (_, t1) in zip(marks, marks[1:]):
    seg = [r for r in rows if t0 <= r[0] < t1]
    out = []
    for j, n in enumerate(names, 1):
        v = [math.degrees(b[j] - a[j]) / (b[0] - a[0]) for a, b in zip(seg, seg[3:]) if b[0] > a[0]]   # speed over 3 samples (~60 ms)
        acc = [(y - x) / 0.02 for x, y in zip(v, v[1:])]
        if v: out.append(f"{n} peak {max(abs(x) for x in v):.0f} dps, peak accel {max(abs(x) for x in acc):.0f}")
    print(f"{name}: " + "; ".join(out))
json.dump(rows, open("/tmp/measure-rows.json", "w"))
