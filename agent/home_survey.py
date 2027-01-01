"""Look around after being set down and send each view to MaiPai Home's place memory.

Run with the apps' Python, the one that has the camera library: /venvs/apps_venv/bin/python home_survey.py
It prints one line on stdout, "SURVEY {...}", which the kit service reads; everything else goes to stderr.
"""
import json
import os
import sys
import time
import urllib.request

from maipai_bot_host.link.plain_session import PlainSession
from maipai_bot_host.presence import room_survey
from maipai_bot_host.presence.room_survey import survey_id  # noqa: F401  (one random id per survey; read here)

import daemon_link
import handling_watch
import head_control
import home_pair
import home_ports
import motion_gate
import survey

DAEMON_API = daemon_link.url()


def acquire_media():
    """Hand the camera back to the robot, which the daemon let go while it slept."""
    request = urllib.request.Request(DAEMON_API + "/api/media/acquire", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            response.read()
    except Exception as exc:
        print(f"the daemon did not hand back the media ({type(exc).__name__}); trying the camera anyway", file=sys.stderr, flush=True)


def _home(base):
    """Where Home's vision calls go (its leased port when it has one) and the session that reaches it: the standard library
    only, with the household certificate."""
    return home_ports.HomePorts(base).base_for("vision"), PlainSession(home_pair.ssl_context())


def post_frame(base, cookie, sid, jpeg, yaw, pitch, seen=None):
    """Send one picture (the shared call, maipai_bot_host.presence.room_survey.post_frame): the HTTP status Home answered,
    or 0 when Home could not be reached. seen["recognized"] is set when Home answers that it already knows this room."""
    target, session = _home(base)
    status = room_survey.post_frame(target, "", sid, jpeg, yaw, pitch, seen, session=session, cookie_line=cookie, origin=target)
    if status == 0:
        print(f"Home could not be reached at {base}; check the address in AGENT_HOME_URL", file=sys.stderr, flush=True)
    return status


def finish_survey(base, cookie, sid):
    """Ask Home what the pictures added up to (the shared call): its reply dict, or None when it did not answer."""
    target, session = _home(base)
    reply = room_survey.finish_survey(target, "", sid, session=session, cookie_line=cookie, origin=target)
    if reply is None:
        print("Home did not answer the finish call; the room stays unnamed until the next survey", file=sys.stderr, flush=True)
    return reply


def daemon_get(path):
    with urllib.request.urlopen(DAEMON_API + path, timeout=5) as response:
        return json.loads(response.read() or b"null")


def speaking(get=daemon_get):
    """True while the microphone array hears speech: the look holds still a little longer, then goes on (it may be a television).

    No answer counts as quiet. Only her name ends a look-around, and the kit service does that by stopping this program."""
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
        if not handling_watch.blocked():
            survey._turned(move, 0.0, 0.0, time.sleep)    # face the front again, unless someone holds her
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
