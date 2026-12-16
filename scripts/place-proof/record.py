"""Record a sweep of head positions and save one picture per view."""
import json
import re
import time
from pathlib import Path

_NAME_OK = re.compile(r"^[A-Za-z0-9_-]+$")


def sweep_yaws(limit_deg=150.0, step_deg=45.0):
    """Return yaw targets from negative to positive through zero, never beyond the limit."""
    if step_deg <= 0:
        raise ValueError("The step size must be greater than zero. Pick a step like 45.0.")
    steps = int(limit_deg // step_deg)
    return [round(i * step_deg, 6) for i in range(-steps, steps + 1)]


def record_sweep(name, out_dir, move, grab, yaws, pitch=0.0, settle_s=0.0, held=lambda: False, sleep=time.sleep, clock=time.time):
    """Move through the yaws, grab a picture at each stop, and write a manifest.

    held() says the robot is lifted or lying down. Then no move is made, a picture taken in the hand is dropped,
    and the sweep ends with "stopped": "held" in its manifest.
    """
    if not _NAME_OK.match(name):
        raise ValueError(
            "The sweep name may hold only letters, digits, - and _. Pick a name like kitchen-day1."
        )
    folder = Path(out_dir) / name
    folder.mkdir(parents=True, exist_ok=True)

    views = []
    stopped = None
    for index, yaw in enumerate(yaws):
        if held():
            stopped = "held"
            break
        reached_yaw, reached_pitch = move(yaw, pitch)
        sleep(settle_s)
        if held():
            stopped = "held"
            break
        jpeg = grab()
        if jpeg is None:
            continue
        file_name = f"view_{index}.jpg"
        (folder / file_name).write_bytes(jpeg)
        views.append({"file": file_name, "yaw": reached_yaw, "pitch": reached_pitch})

    manifest = {"name": name, "taken_at": clock(), "views": views}
    if stopped:
        manifest["stopped"] = stopped
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest
