"""Intent: prove on the robot that a MaiPai Agent turn looks human and idle looks alive. Wakes the robot, runs the real body helper
(home_body.py), asks it for three turns and reads the pose back: the head must lead the body, nothing may pass the speed limit,
and between turns the antennas and the head height must keep moving (breathing).
Usage: copy to the robot and run `python3 robot-turn-measure.py` while it is asleep and nobody is talking to it.
Placement: bot-owned. Upstream: none."""
import json, math, os, subprocess, threading, time, urllib.request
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
            h = s["head_pose"]
            rows.append((time.monotonic(), math.degrees(s["body_yaw"]), math.degrees(h["yaw"]), math.degrees(h["pitch"]), math.degrees(h["roll"]),
                         math.degrees(s["antennas_position"][0]), h["z"] * 1000))
        except Exception: pass
        stop.wait(max(0, 0.02 - (time.monotonic() - t0)))
def wait_idle(limit=25):
    t = time.monotonic()
    while time.monotonic() - t < limit:
        time.sleep(0.3)
        if not get("/api/move/running"): return
threading.Thread(target=sample, daemon=True).start()
post("/api/motors/set_mode/enabled"); time.sleep(0.5)
post("/api/move/play/wake_up"); wait_idle(); time.sleep(1)
here = os.path.expanduser("~/maipai-agent")
body = subprocess.Popen(["/venvs/apps_venv/bin/python", "-u", os.path.join(here, "home_body.py")], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                        stderr=open("/tmp/turn-measure-body.log", "w"), text=True, bufsize=1, cwd=here,
                        env=dict(os.environ, AGENT_HOME_URL="http://127.0.0.1:9", AGENT_HOME_COOKIE="none"))
def say(item):
    body.stdin.write(json.dumps(item) + "\n"); body.stdin.flush()
marks = []
time.sleep(12); say({"command": "listening"})          # the helper takes a while to connect to the robot
time.sleep(5)          # the antennas come down from the wake-up pose first
marks.append(("idle 10 s", time.monotonic())); time.sleep(10)
for yaw, wait in ((50, 6), (-40, 7), (0, 6)):
    marks.append((f"turn to {yaw}", time.monotonic())); say({"command": "turn_to", "yaw": yaw}); time.sleep(wait)
# A new target while the last turn is nearly done: the turn must still arrive in a few seconds, never crawl (683 s on 2026-12-20).
marks.append(("retargeted turn to 70", time.monotonic())); say({"command": "turn_to", "yaw": 50}); time.sleep(1.55)
say({"command": "turn_to", "yaw": 90, "clear": True}); time.sleep(8)
marks.append(("end", time.monotonic()))
say({"command": "quit"})
try: body.wait(8)
except Exception: body.kill()
post("/api/move/play/goto_sleep"); wait_idle(); stop.set()
print("samples", len(rows), "rate Hz", round(len(rows) / (rows[-1][0] - rows[0][0]), 1))
def peak(seg, j, window=0.15):
    """The fastest speed over at least `window` seconds. A shorter one reads timing jitter of the requests as speed."""
    top, i = 0.0, 0
    for r in seg:
        while r[0] - seg[i + 1][0] >= window if i + 1 < len(seg) else False:
            i += 1
        if r[0] - seg[i][0] >= window:
            top = max(top, abs(r[j] - seg[i][j]) / (r[0] - seg[i][0]))
    return top
def arrives(seg, j):
    """Seconds until the part has made 90 percent of its move."""
    start, end = seg[0][j], seg[-1][j]
    if abs(end - start) < 2: return None
    for r in seg:
        if abs(r[j] - start) >= 0.9 * abs(end - start): return r[0] - seg[0][0]
for (name, t0), (_, t1) in zip(marks, marks[1:]):
    seg = [r for r in rows if t0 <= r[0] < t1]
    if len(seg) < 10: print(name, "too few samples"); continue
    span = lambda j: max(r[j] for r in seg) - min(r[j] for r in seg)
    if name.startswith("idle"):
        print(f"{name}: antenna sway {span(5):.1f} deg, head height {span(6):.1f} mm, head yaw wander {span(2):.1f} deg, antenna peak {peak(seg, 5):.0f} dps")
    else:
        print(f"{name}: head {seg[0][2]:.0f} to {seg[-1][2]:.0f} peak {peak(seg, 2):.0f} dps arrives {arrives(seg, 2)}; body {seg[0][1]:.0f} to {seg[-1][1]:.0f} "
              f"peak {peak(seg, 1):.0f} dps arrives {arrives(seg, 1)}; pitch dip {span(3):.1f} deg, roll lean {span(4):.1f} deg, antenna trail {span(5):.1f} deg")
print(open("/tmp/turn-measure-body.log").read()[-1500:])
if os.environ.get("SERIES"):
    (name, t0), (_, t1) = marks[1], marks[2]
    last = -1.0
    for r in rows:
        if t0 - 0.5 <= r[0] < t1 and r[0] - last >= 0.2:
            last = r[0]
            print(f"  t {r[0] - t0:5.2f} head {r[2]:6.1f} body {r[1]:6.1f} pitch {r[3]:5.1f} roll {r[4]:5.1f} ant {r[5]:6.1f} z {r[6]:5.1f}")
