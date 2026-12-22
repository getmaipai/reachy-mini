"""Look around after being set down and send each view to MaiPai Home's place memory.

Run with the apps' Python, the one that has the camera library: /venvs/apps_venv/bin/python home_survey.py
It prints one line on stdout, "SURVEY {...}", which the kit service reads; everything else goes to stderr.
"""
import json
import os
import random
import string
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import handling_watch
import head_control
import home_pair
import home_ports
import motion_gate
import survey

DAEMON_API = "http://127.0.0.1:8000"
ID_LEN = 12               # long enough that two surveys never share a name, short enough to read in a log
HTTP_TIMEOUT_S = 30.0


def survey_id():
    """One random id for this survey: letters and digits only, so it needs no escaping in a URL."""
    alphabet = string.ascii_letters + string.digits
    return "".join(random.choice(alphabet) for _ in range(ID_LEN))


def acquire_media():
    """Hand the camera back to the robot, which the daemon let go while it slept."""
    request = urllib.request.Request(DAEMON_API + "/api/media/acquire", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            response.read()
    except Exception as exc:
        print(f"the daemon did not hand back the media ({type(exc).__name__}); trying the camera anyway", file=sys.stderr, flush=True)


def post_frame(base, cookie, sid, jpeg, yaw, pitch, seen=None):
    """Send one picture: the HTTP status Home answered, or 0 when Home could not be reached.

    seen["recognized"] is set when Home answers that it already knows this room."""
    query = urllib.parse.urlencode({"yaw": yaw, "pitch": pitch})
    url = f"{base}/api/devices/me/survey/{sid}/frame?{query}"
    target = home_ports.HomePorts(base).base_for("vision")
    url = f"{target}/api/devices/me/survey/{sid}/frame?{query}"
    request = urllib.request.Request(url, data=jpeg, method="POST",
                                     headers={"Content-Type": "image/jpeg", "Cookie": cookie, "Origin": target})
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_S, context=home_pair.ssl_context()) as response:
            body = response.read()
            if seen is not None:
                try:
                    seen["recognized"] = bool(json.loads(body).get("recognized"))
                except (ValueError, AttributeError):
                    pass              # an older Home says nothing about it: look through the whole plan
            return response.status
    except urllib.error.HTTPError as exc:
        return exc.code
    except (urllib.error.URLError, OSError) as exc:
        print(f"Home could not be reached at {base} ({exc}); check the address in AGENT_HOME_URL", file=sys.stderr, flush=True)
        return 0


def finish_survey(base, cookie, sid):
    """Ask Home what the pictures added up to: its reply dict, or None when it did not answer."""
    url = f"{base}/api/devices/me/survey/{sid}/finish"
    target = home_ports.HomePorts(base).base_for("vision")
    url = f"{target}/api/devices/me/survey/{sid}/finish"
    request = urllib.request.Request(url, data=json.dumps({}).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "Cookie": cookie, "Origin": target})
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_S, context=home_pair.ssl_context()) as response:
            return json.loads(response.read())
    except Exception as exc:
        print(f"Home did not answer the finish call ({type(exc).__name__}); the room stays unnamed until the next survey",
              file=sys.stderr, flush=True)
        return None


def daemon_get(path):
    with urllib.request.urlopen(DAEMON_API + path, timeout=5) as response:
        return json.loads(response.read() or b"null")


def speaking(get=daemon_get):
    """True while the microphone array hears speech. No answer counts as quiet: the look-around goes on."""
    try:
        return bool((get("/api/state/doa") or {}).get("speech_detected"))
    except Exception:
        return False


def refuse_during_conversation(running=motion_gate.conversation_running):
    if running():
        raise RuntimeError("A conversation is under way, so the look-around will not move the head. "
                           "Wait until the robot goes to sleep, or say go to sleep, then run it again.")


def survey_mover(robot, create_head_pose):
    """The look-around's one way to move: asked of a HeadController like every other program that moves the head."""
    owner = head_control.HeadController(head_control.NeverHolding, lambda _robot, _manager, yaw, pitch, _seconds, source="survey", **_kw:
                                        motion_gate.goto_from_here(robot, create_head_pose, yaw, pitch, head_alone_deg=survey.HEAD_ALONE_DEG), (0.0, 0.0))

    def move(yaw, pitch):
        """Turn head and body to one stop, timed from where the robot really is, and report where they ended up."""
        return owner.move(robot, None, yaw, pitch, 0.0, source="survey")
    return move


def main():
    refuse_during_conversation()
    base = os.environ.get("AGENT_HOME_URL", "").strip().rstrip("/")
    if not base:
        raise RuntimeError("AGENT_HOME_URL is not set; put the Home address in ~/maipai-agent/agent.env, for example "
                           "AGENT_HOME_URL=http://192.0.2.20:8787")
    token = home_pair.read_token()
    cookie = home_pair.session_cookie(base, token)
    sid = survey_id()
    acquire_media()

    from reachy_mini import ReachyMini
    from reachy_mini.utils import create_head_pose
    robot = ReachyMini(connection_mode="localhost_only", log_level="ERROR", media_backend="default")
    if not motion_gate.wait_until_still(daemon_get):
        raise RuntimeError("Another move was still running after 10 seconds, so the look-around did not start. "
                           "Wait until the robot is still, then run it again.")

    move = survey_mover(robot, create_head_pose)

    def grab():
        """One JPEG of what the camera faces now, or None when it gives nothing."""
        for _ in range(20):
            jpeg = robot.media.get_frame_jpeg()
            if jpeg:
                return bytes(jpeg)
            time.sleep(0.2)
        return None

    seen = {}

    def send(jpeg, yaw, pitch):
        return post_frame(base, cookie, sid, jpeg, yaw, pitch, seen)

    try:
        result = survey.run_survey(move, grab, send, lambda: finish_survey(base, cookie, sid), handling_watch.blocked,
                                   survey.glance_plan(), recognized=lambda: bool(seen.get("recognized")), heard=speaking)
        if not handling_watch.blocked() and result.get("stopped") != "spoken":
            survey._turned(move, 0.0, 0.0, time.sleep)    # face the front again, unless someone holds her or is talking to her
        print(f"SURVEY {json.dumps(result)}", flush=True)
    finally:
        try:
            robot.media.close()
        except Exception:
            pass


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print('SURVEY {"stopped": "home", "sent": 0}', flush=True)
        print(f"The look-around stopped: {exc}. Read ~/maipai-agent/home.log, then run home_survey.py by hand to see what "
              f"is wrong.", file=sys.stderr, flush=True)
