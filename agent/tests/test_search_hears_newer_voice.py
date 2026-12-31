"""While the robot looks about for a speaker, the next voice is not the old one: it may turn the head."""
import json
import math

import home_client


class Alive:
    def poll(self):
        return None


def sent(body):
    out = []
    while not body.lines.empty():
        out.append(json.loads(body.lines.get_nowait()))
    return out


def test_plan_l2_a_second_voice_during_a_search_is_heard():
    body = home_client.BodyFeatures(enabled=True)
    body.proc = Alive()

    def speak(start, end, target):
        for i in range(round((end - start) / 0.2)):
            now = start + i * 0.2
            angle = math.radians(90 - target + (i % 3) * 0.5)
            body.on_poll(now, {"angle": angle, "speech_detected": True}, {"head_pose": {"yaw": 0.0}}, False, False)

    speak(100.0, 101.0, 40.0)
    assert [c["command"] for c in sent(body) if c["command"] == "turn_to"] == ["turn_to"]
    turned_at = body.last_target[0]
    speak(101.0, 103.0, 40.0)
    body.state("thinking", now=103.0)          # nobody in view: the client asks for a search
    assert "scan" in [c["command"] for c in sent(body)]
    speak(103.0, turned_at + home_client.TURN_REARM_S, -50.0)      # someone else, with no pause in the speech
    assert [c for c in sent(body) if c["command"] == "turn_to" and c["yaw"] < 0]
