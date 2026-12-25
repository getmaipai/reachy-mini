"""Room light for the eyes, on this robot: only the sensor read. The rule (exposure to brightness) is commons
`maipai_bot_host.presence.ambient_light` (capability ambient_light)."""
import re
import subprocess

from maipai_bot_host.presence import ambient_light as _shared


class ReachySensor:
    """The seam: exposure and analogue gain from the camera's v4l2 sub-device."""

    def __init__(self, device, run=subprocess.run):
        self.device, self.run = device, run

    def read_exposure(self):
        out = self.run(["v4l2-ctl", "-d", self.device, "--get-ctrl", "exposure,analogue_gain"], capture_output=True, text=True, timeout=3).stdout
        v = dict(re.findall(r"(\w+): (\d+)", out))
        return int(v["exposure"]), int(v["analogue_gain"])


def find_sensor(run=subprocess.run):
    for n in range(4):
        d = f"/dev/v4l-subdev{n}"
        try:
            out = run(["v4l2-ctl", "-d", d, "--get-ctrl", "exposure,analogue_gain"], capture_output=True, text=True, timeout=3).stdout
            if "exposure" in out:
                return d
        except Exception:
            pass
    return None


def room_level(sensor):
    """(intensity scale, EV) for the room, or (None, None) when it cannot be read. `sensor` is a device path or a ReachySensor."""
    return _shared.room_level(ReachySensor(sensor) if isinstance(sensor, str) else sensor)
