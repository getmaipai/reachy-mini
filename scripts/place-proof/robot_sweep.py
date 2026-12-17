"""Run one recorded sweep on the robot. Proof of concept for place memory phase 0; retired when Home has place memory.

Run on the robot while the kit is stopped: /venvs/apps_venv/bin/python robot_sweep.py NAME OUT_DIR
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

from record import record_sweep, sweep_yaws



def start_guard(start, blocked=None):
    """Start the kit's carry and fall watch and return held(). With no watch the head never moves.

    The watch takes the torque off when the robot is lifted and sets the flag `blocked` reads; it is the same
    code the kit runs. Fail closed: a sweep that cannot be stopped by a lift does not start.
    """
    if start() is None:
        raise SystemExit("The carry and fall watch did not start, so the sweep will not move the head. "
                         "Run agent/install.sh on the robot to put the watch back, then record again.")
    if blocked is None:
        import handling_watch
        blocked = handling_watch.blocked
    return blocked


def main(name, out_dir):
    kit = Path.home() / "maipai-agent"
    sys.path.insert(0, str(kit))                            # the kit's own modules: its motion limits and its carry watch
    # The watch's package is in the kit's Python 3.13 environment and the camera library in the apps' 3.12 one. The package is
    # plain Python, so it is added last: nothing here can shadow what the apps' environment already has.
    sys.path.extend(str(p) for p in sorted((kit / ".venv" / "lib").glob("python3*/site-packages")))
    import handling_watch
    import motion_gate
    if motion_gate.conversation_running():
        raise SystemExit("A conversation is under way, so the sweep will not move the head. "
                         "Wait until the robot goes to sleep, or say go to sleep, then run it again.")
    from reachy_mini import ReachyMini
    from reachy_mini.utils import create_head_pose
    request = urllib.request.Request("http://127.0.0.1:8000/api/media/acquire", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(request, timeout=5).read()
    except Exception as exc:
        print(f"media acquire did not answer ({type(exc).__name__}); trying the camera anyway", flush=True)
    def daemon(path, body=None, timeout=5):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request("http://127.0.0.1:8000" + path, data=data, method="GET" if body is None else "POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read()
        return json.loads(raw) if raw else {}

    held = start_guard(lambda: handling_watch.start(daemon, lambda path, body=None, timeout=5: daemon(path, body or {}, timeout),
                                                    lambda name: None, lambda line: print(line, flush=True)))
    robot = ReachyMini(connection_mode="localhost_only", log_level="ERROR", media_backend="default")
    if not motion_gate.wait_until_still(daemon):
        raise SystemExit("Another move was still running after 10 seconds, so the sweep did not start. "
                         "Wait until the robot is still, then run it again.")

    def move(yaw, pitch):
        return motion_gate.goto_from_here(robot, create_head_pose, yaw, pitch)

    def grab():
        for _ in range(20):
            jpeg = robot.media.get_frame_jpeg()
            if jpeg:
                return bytes(jpeg)
            time.sleep(0.2)
        return None

    try:
        manifest = record_sweep(name, out_dir, move, grab, sweep_yaws(limit_deg=min(150.0, motion_gate.YAW_LIMIT_DEG)),
                                settle_s=1.0, held=held)
        print(json.dumps({"name": name, "views": len(manifest["views"]), "stopped": manifest.get("stopped")}), flush=True)
    finally:
        if not held():
            move(0.0, 0.0)
        try:
            robot.media.close()
        except Exception:
            pass


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Give a sweep name and an output folder: robot_sweep.py kitchen-day1 /tmp/place-proof/out")
    main(sys.argv[1], sys.argv[2])
