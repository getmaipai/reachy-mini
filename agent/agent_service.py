"""MaiPai interim companion kit for Reachy Mini: the kit service.

A stopgap until MaiPai's local brain runs on the robot. It sits beside
Pollen's software and changes none of it. It:
  - drives the Reachy Eyes LED board from what the robot is doing
  - wakes the robot and starts the chat app at boot
  - puts the robot to sleep after a quiet stretch
  - listens for "Hey Reachy" while asleep (wake_listener.py) and wakes it
It reads:
  - the daemon's status API: awake or asleep (head pose), apps, media
  - the daemon's journal: conversation app events (emotions, dances, speech)
  - the camera sensor's exposure and gain: room brightness
Log: ~/maipai-agent/agent.log. Settings: ~/maipai-agent/agent.env (see README).
"""
import json
import math
import os
import queue
import random
import re
import signal
import subprocess
import sys
import threading
import types
from maipai_bot_host import mind_tap
from maipai_bot_host.envvars import env_value
import time
import urllib.request
import datetime
import contextlib
from collections import deque

os.environ["ORT_DISABLE_TELEMETRY"] = "1"   # onnxruntime phones home to Microsoft unless this is set before it is imported; the kit sends nothing out

import functools
import serial
import reachy_eyes
import daemon_link

# A frozen eye board blocks writes forever: give every port a write timeout.
serial.Serial = functools.partial(serial.Serial, write_timeout=1.0)

KIT = os.path.expanduser("~/maipai-agent")
LOG = os.path.join(KIT, "agent.log")
CONVERSATION_STATE = os.path.join(KIT, "conversation.state")      # open=0|1 at=<seconds>: scripts/agent-deploy.sh waits on it
API = daemon_link.url()      # the daemon address


def setting(name, default):
    """Read a setting from the environment (agent.env is loaded by run.sh)."""
    return env_value(name, default, type(default))


WAKE_CONFIRM_S = 12.0          # how long a body gets to confirm it is awake before it refuses to speak (wake_failed)
AUTO_SLEEP_MIN = setting("AGENT_AUTO_SLEEP_MIN", 10.0)   # 0 turns auto-sleep off
# A person who comes into view after the room was empty gets one small perk from the resting robot (no wake, no words). "1" on, "log" decide and
# log but never move, "0" off. On by default: the perk is 8 degrees at rest, at most one in 5 minutes, never asleep or in quiet hours.
REST_NOTICE = setting("AGENT_REST_NOTICE", "1").lower()
STARE_REST_MIN = setting("AGENT_WAKE_STARE_REST_MIN", 30.0)   # with look to wake on: minutes it rests head up before sleeping
REST_SWAY_S = 4.0                                             # resting, it still breathes: a head that never moves looks dead
BOOT_TO_CHAT = setting("AGENT_BOOT_TO_CHAT", 0)          # 1 wakes and chats at boot; the default is a silent, asleep boot
WAKE_WORD = setting("AGENT_WAKE_WORD", 1)                # 1 listens for "Hey Reachy" while asleep
WAKE_THRESHOLD = setting("AGENT_WAKE_THRESHOLD", 0.7)
SOFT_WORD_HEAD = setting("AGENT_SOFT_WORD_HEAD", -1)   # unset runs the name head when models/reachy_name.onnx is installed; 0 turns it off (home_report.name_head_on)
CLIPS = setting("AGENT_CLIPS", 0)                       # 1 says canned clips when Local Mini is down (agent/clips); off until the owner turns it on
AGENT = setting("AGENT_BODY_API", 0)                       # 1 starts the body agent API (agent_api.py) for the brain computer; off until proven on a robot
AGENT_DISCOVERY = setting("AGENT_DISCOVERY", 0)
BRAIN_MODE = setting("AGENT_BRAIN_MODE", "agent")      # stock, agent, or home (MaiPai Home answers; Pollen's chat app is not started)
# A robot whose agent.env still says spark runs the same agent mode.
BRAIN_MODE = "agent" if BRAIN_MODE == "spark" else BRAIN_MODE
SLEEP_SOUND_VOLUME = setting("AGENT_SLEEP_SOUND_VOLUME", 0.5)   # Home mode only: the sleep sound at this share of the volume (robot.sleep_sound_volume); 1 leaves it unchanged
VOLUME = setting("AGENT_VOLUME", 90)                      # speaker volume, set at start and after each wake
SURVEY = setting("AGENT_SURVEY", 1)                       # 1 looks around after being set down and sends the pictures to Home's place memory
ANTENNA_APPSTART_WINDOW = 30.0                          # seconds an antenna touch still owns the appstart that follows it


from motor_guard import BackendGuard, MotorGuard, StockAppGuard
import handling_watch
import announce
import reply_clips
import safety_alarm
import room_file
import wake_first
import camera_light
import care_mood_unit
from maipai_bot_host.presence import wake_blink
from maipai_bot_host.presence import wake_stats
import thermal_shed
import home_report
SOFT_WORD_MODE = home_report.soft_word_mode(setting("AGENT_SOFT_WORD_MODE", ""), SOFT_WORD_HEAD, os.path.join(KIT, "models"))
SOFT_WORD_RUNS = SOFT_WORD_MODE in ("shadow", "on")   # the listener runs the name head (it needs the model file)
SOFT_WORD_ON = SOFT_WORD_MODE in ("on", "words")      # only then does the name wake the robot and Home hear the wake_soft_word capability
WORDS_MIN_S = setting("AGENT_SOFT_WORDS_MIN_S", 0.9)      # words route: a burst this long or longer is a wake candidate; a burst counts 0.4 s of hang, so 0.5 s is a single click
WORDS_MIN_CLIP_S = 0.4                                      # words route: the kept clip must hold this much sound, or there is nothing for Home to read
SOFT_HOLD_S = setting("AGENT_SOFT_HOLD_S", 8.0)    # after a conversation closes, no quiet check for this long unless the wake word is said (the reply's tail or room echo is not new speech)
SOFT_WINDOW_S = 8.0       # a quiet wake waits this long for Home (it drops after 6 s of silence); the wake listener stays on meanwhile
WORDS_PER_HOUR = setting("AGENT_SOFT_WORDS_PER_HOUR", 120)  # words route: most quiet wakes in an hour, so a television costs the hub a bounded number of transcriptions
import offline_alerts
import head_control
import body_features
import posture as posture_store
import home_channel
import home_clips
import media_words
import home_pair
import motion_gate
import sound_out
import startup_lockout
import owner_volume
import sleep_sound
import speaker
import reply_listen
import survey
import wake_bearing

def _append(path, text):
    """Add one block to a kit log file, or say on stderr where it went when the folder will not take it."""
    try:
        os.makedirs(KIT, exist_ok=True)
        with open(path, "a") as f:
            f.write(text)
    except OSError as ex:
        print(f"could not write {path}: {ex}. Check that this user owns {KIT}.", file=sys.stderr, flush=True)


VISION_ASK, VISION_CLEAR = "/tmp/maipai-vision-ask", "/tmp/maipai-vision-clear"   # the wake blink: eyes ask, camera answers
TURNS_LOG = "/tmp/maipai-turns.log"   # written only while Home's turn trace is on; memory only, gone at the next restart
TURNS_KEPT = 100


def note_turn(word, text, path=TURNS_LOG):
    """Keep what Home heard and what it answered, so "it did not answer me" can be read back."""
    try:
        try:
            with open(path) as old:
                kept = old.read().splitlines()
        except FileNotFoundError:
            kept = []
        kept.append(f"{time.strftime('%H:%M:%S')} {'heard' if word == 'USER' else 'said'}: {text}")
        with open(path, "w") as out:
            out.write("\n".join(kept[-TURNS_KEPT:]) + "\n")
    except OSError:
        pass                              # a record is never worth a lost conversation


def record_turn(word, text, tracing, path=TURNS_LOG):
    """ROBOT-TRACE-01: keep the line while Home allows it (trace on, not a child or teen); while it is off, delete what an earlier trace kept."""
    if tracing:
        note_turn(word, text, path=path)
        return
    try:
        os.remove(path)
    except OSError:
        pass                              # nothing kept


def log(msg):
    _append(LOG, f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")


# ---------- looks ----------
# A look is the steady part: color, intensity, breathing (energy),
# asymmetry, shimmer. Effects (blink, ack, startle) are one-shots.
def L(c="WHITE", i=0.87, en=0.0, a=0.1, sh=0.0):
    return dict(c=c, i=i, en=en, a=a, sh=sh)


IDLE = L(en=0.15)
LISTEN = L("CYAN", 0.95, 0.0)
THINK = L(i=0.8, a=0.3, sh=0.5)
SPEAK = L(i=0.9, en=0.25)
SLEEPY = L("AMBER", 0.2, 0.0)
ERROR = L("RED", 0.7, 0.8)
OFFLINE_SWAP_S = 0.8          # cannot reach Home: the eyes swap between amber and blue this often


def offline_look(now):
    return L("AMBER" if int(now / OFFLINE_SWAP_S) % 2 == 0 else "BLUE", 0.7)


ALARM = L("AMBER", 0.95, 0.8)        # the safety alarm: a strong amber pulse (red stays the fault look)
OFF = L("OFF", 0.0)

# The idle eyes are always white (owner, 2026-12-31: a colored resting look is scary). The care mood still counts and Home still
# explains it in the check-in; it never colors the eyes. Color is for listening, emotions, getting sleepy and faults.


IDLE_SLEEPY = dict(IDLE, i=IDLE["i"] * 0.6)    # AGENT_SURROUNDINGS_MOOD: a sleepy mood rests with dimmer eyes
SURROUNDINGS = None                           # lively_extras.Surroundings, made in main() when the setting is on


class _MoodLook:
    at, look = -1e9, None


MOOD_LOOK = _MoodLook()
MOOD_READ_S = 5.0           # the record is a small file read; the loop asks every 50 ms


def idle_look(now):
    """The resting look: white, dimmer when the surroundings mood is sleepy, read at most every MOOD_READ_S seconds."""
    if now - MOOD_LOOK.at >= MOOD_READ_S or MOOD_LOOK.look is None:
        MOOD_LOOK.at = now
        MOOD_LOOK.look = IDLE
        try:
            if SURROUNDINGS is not None and SURROUNDINGS.sleepy():
                MOOD_LOOK.look = IDLE_SLEEPY
        except Exception as exc:
            log(f"surroundings mood: could not read it: {exc}")
    return MOOD_LOOK.look


RAINBOW = ["RED", "AMBER", "GREEN", "CYAN", "BLUE", "MAGENTA"]

# Emotion families: (look, script name). Every emotion in Pollen's library.
FAMILIES = [
    ("happy", L("AMBER", 0.95, 0.35), "cheerful1 enthusiastic1 enthusiastic2 proud1 proud2 proud3 success1 success2 grateful1 welcoming1 welcoming2"),
    ("laugh", L("AMBER", 0.95, 0.35), "laughing1 laughing2"),
    ("love", L("MAGENTA", 0.8, 0.5), "loving1"),
    ("calm", L("CYAN", 0.7, 0.3), "serenity1 calming1 relief1 relief2 understanding1 understanding2 helpful1 helpful2"),
    ("curious", L("WHITE", 0.95, 0.0), "curious1 attentive1 attentive2 inquiring1 inquiring2 inquiring3 come1 waiting"),
    ("thinking", THINK, "thoughtful1 thoughtful2"),
    ("surprised", L("WHITE", 1.0, 0.0), "amazed1 surprised1 surprised2 oops1 oops2"),
    ("scared", L("CYAN", 0.45, 0.0, 0.6, 0.4), "scared1 fear1 anxiety1"),
    ("sad", L("BLUE", 0.35, 0.2), "sad1 sad2 downcast1 lonely1 resigned1 exhausted1 tired1 boredom1 boredom2"),
    ("dying", L("WHITE", 0.8), "dying1"),
    ("rage", L("RED", 0.9, 0.6), "furious1 rage1 frustrated1 reprimand1 reprimand2 reprimand3 go_away1 displeased1 displeased2"),
    ("annoyed", L("RED", 0.8, 0.3), "irritated1 irritated2 impatient1 impatient2"),
    ("disgust", L("GREEN", 0.55, 0.0, 0.7), "disgusted1 contempt1"),
    ("unsure", L("WHITE", 0.6, 0.1, 0.6), "confused1 uncertain1 lost1 incomprehensible2 indifferent1 uncomfortable1"),
    ("shy", L("WHITE", 0.4, 0.1, 0.6), "shy1"),
    ("yes", L("WHITE", 0.9), "yes1"),
    ("no", L("WHITE", 0.85), "no1 no_excited1"),
    ("sadyesno", L("BLUE", 0.35, 0.2), "yes_sad1 no_sad1"),
    ("sleep", SLEEPY, "sleep1 mini-deep-sleep"),
    ("wake", IDLE, "wake-mini-up"),
    ("party", L("RED", 0.95, 0.2), "dance1 dance2 dance3"),
    ("electric", L("CYAN", 0.95, 0.2, 0.3, 0.7), "electric1"),
    ("knock", L("WHITE", 0.9), "toc-toc-toc"),
    ("sweep", L("RED", 0.8), "switch-personality"),
    ("tag", L("BLUE", 0.8, 0.7), "write-tag"),
]
# Plain intents the app may pass instead of a move name.
ALIAS = {"happy": "cheerful1", "joy": "cheerful1", "angry": "furious1", "mad": "furious1", "excited": "enthusiastic1",
         "love": "loving1", "afraid": "scared1", "surprise": "surprised1", "sleepy": "tired1", "thinking": "thoughtful1",
         "think": "thoughtful1", "bored": "boredom1", "calm": "calming1", "laugh": "laughing1", "dance": "dance1",
         "disgust": "disgusted1", "thanks": "grateful1", "hello": "welcoming1", "welcome": "welcoming1", "annoyed": "irritated1"}
EMO = {}
for fam, look, names in FAMILIES:
    for n in names.split():
        EMO[n] = (fam, look)

# Durations of each recorded move in seconds (read from Pollen's libraries).
def load_pollen(path=None):
    """What the kit knows about Pollen's software (data/pollen.json): the app version it was proved with, move lengths, journal patterns."""
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "pollen.json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return {"app_version": str(data["app_version"]),
                "emotion_seconds": {str(k): float(v) for k, v in data["emotion_seconds"].items()},
                "dance_seconds": {str(k): float(v) for k, v in data["dance_seconds"].items()},
                "journal_patterns": [(re.compile(rx), str(kind)) for rx, kind in data["journal_patterns"]]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, re.error) as ex:
        raise RuntimeError(f"The robot's data file {path} is missing or broken ({ex}). Deploy the kit again.") from ex


POLLEN = load_pollen()
EMO_DUR, DANCE_DUR = POLLEN["emotion_seconds"], POLLEN["dance_seconds"]


def script(fam, dur):
    """Timed one-shots for a family: list of (seconds, op)."""
    s = []
    if fam in ("happy",):
        s = [(0.1, "ACK"), (1.2, "BLINK"), (1.45, "BLINK")]
    elif fam == "laugh":
        s = [(t, "BLINK") for t in (0.4, 0.65, 1.6, 1.85)]
    elif fam == "love":
        s = [(1.5, "LONGBLINK")]
    elif fam == "curious":
        s = [(0.05, "ACK")]
    elif fam == "surprised":
        s = [(0.0, "STARTLE")]
    elif fam == "scared":
        s = [(0.0, "STARTLE")]
    elif fam == "sad" or fam == "sadyesno":
        s = [(1.0, "LONGBLINK"), (dur * 0.6, "LONGBLINK")]
    elif fam == "dying":
        s = [(t, "BLINK") for t in (0.5, 0.9, 1.1, 1.6)] + [(2.0, "FADEOFF"), (dur - 0.6, "FADEON")]
    elif fam == "annoyed":
        s = [(t, "BLINK") for t in (0.3, 0.55, 1.5, 1.75)]
    elif fam == "yes":
        s = [(0.2, "ACK"), (0.9, "ACK")]
    elif fam == "no":
        s = [(0.3, "DIP"), (1.0, "DIP")]
    elif fam == "knock":
        s = [(t, "BLINK") for t in (0.6, 1.1, 1.6)]
    elif fam in ("party", "electric", "sweep"):
        s = [(0.0, "PARTY")]
    return s


# ---------- the eyes device ----------
class Eyes:
    def __init__(self):
        self.e = None
        self.sent = {}
        self.last_ok = 0.0
        self.misses = 0
        self.next_try = 0.0
        self.t = None

    def connect(self):
        try:
            e = reachy_eyes.create()
        except Exception as ex:
            e = None
            log(f"connect error: {ex}")
        if e is None:
            return False
        e._device._serial.write_timeout = 1.0
        self.e = e
        self.sent = {}
        self.last_ok = time.monotonic()
        self.misses = 0
        log("eyes connected")
        return True

    @property
    def ok(self):
        return self.e is not None and self.misses < 2

    def raw(self, cmd):
        if self.e is None:
            return
        try:
            self.e._device._serial.write((cmd + "\n").encode())
        except Exception as ex:
            log(f"write failed ({cmd}): {ex}")

    def apply(self, look, room, fade=None):
        """Send only what changed. Intensity is scaled by the room level."""
        want = dict(look)
        want["i"] = round(max(0.0, min(1.0, look["i"] * room)), 2)
        for k, fmt in (("c", "{v}"), ("i", "INTENSITY {v}"), ("en", "ENERGY {v}"), ("a", "ASYMMETRY {v}"), ("sh", "SHIMMER {v}")):
            v = want[k]
            if self.sent.get(k) != v:
                if k == "c" and fade:
                    self.raw(f"{v} {fade}")
                else:
                    self.raw(fmt.format(v=v))
                self.sent[k] = v

    def check(self, context):
        """Health check every 5 s; reconnect every 30 s while frozen or missing."""
        now = time.monotonic()
        if self.e is None:
            # Connecting to a frozen board can block for 30 s (Linux waits to
            # drain the port on close), so it runs off the main loop.
            if now >= self.next_try and not (self.t and self.t.is_alive()):
                self.next_try = now + 30
                self.t = threading.Thread(target=self.connect, daemon=True)
                self.t.start()
            return
        if now - self.last_ok < 5:
            return
        st = self.e._device.get_status()
        if st and "REACHY_MINI_EYES" in st:
            if self.misses:
                log(f"RECOVERED after {self.misses} misses")
            self.misses = 0
            self.last_ok = now
            return
        self.misses += 1
        self.last_ok = now
        log(f"MISS {self.misses} while {context}")
        if self.misses == 2:
            log(f"FROZEN while {context}. Needs the robot off for 1-2 minutes.")
        if self.misses >= 3:
            dev, self.e = self.e._device, None
            threading.Thread(target=dev.close, daemon=True).start()
            self.next_try = now + 30


# ---------- inputs ----------
def get_json(path, timeout=2):
    return daemon_link.get_json(API + path, timeout)


def _post_raw(path, body=None, timeout=30):
    data = json.dumps(body or {}).encode()
    req = urllib.request.Request(API + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    try:
        return json.loads(raw)
    except ValueError:
        return None


def _head_now():
    """The head's yaw and pitch in degrees, for the gate's speed limit; (0, 0) when the daemon does not say."""
    try:
        pose = get_json("/api/state/full?with_head_pose=true", timeout=1).get("head_pose") or {}
        return math.degrees(pose.get("yaw", 0.0)), math.degrees(pose.get("pitch", 0.0))
    except Exception:
        return 0.0, 0.0


GATE = motion_gate.Gate(_post_raw, blocked=handling_watch.blocked, pose=_head_now)


def post(path, body=None, timeout=30):
    """Every call to the daemon goes through the motion gate (limits, spacing, nothing while held); a refusal raises MoveRefused."""
    if path in (motion_gate.WAKE_UP, motion_gate.SLEEP):
        handling_watch.quiet(handling_watch.WAKE_QUIET_S)      # this move throws the head up or down: it is not a hand
        TOUCH.quiet()                                          # nor an antenna touch: the antennas swing with it
    return GATE.call(path, body, timeout)


def _later(seconds, call):
    timer = threading.Timer(seconds, call)
    timer.daemon = True
    timer.start()


def enable_wake_motors(**how):
    """Motors on for a wake (motion_gate.wake: lift, wanted, lifted). A refusal by the gate's gap (a wake soon after a lift) is sent
    again when the gap has passed, so the robot never talks limp."""
    return motion_gate.wake(post, _later, say=log, **how)


def _put_raw(path, body, timeout=10):
    req = urllib.request.Request(API + path, json.dumps(body).encode(), {"Content-Type": "application/json"}, method="PUT")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        r.read()


def lock_out_stock_startup():
    """Outside stock mode the daemon must never start Pollen's chat app: clear its startup app. True when one was cleared."""
    return startup_lockout.lock_out(lambda: get_json("/api/apps/startup-app", timeout=5),
                                    lambda body: _put_raw("/api/apps/startup-app", body), log)


BEARINGS = wake_bearing.BearingHistory()   # the sound direction over the last seconds, fed by the handling watch's state read


def note_pat():
    """An antenna touch is a pat: the robot counts it as care (care_mood_unit.py)."""
    try:
        care_mood_unit.DEFAULT.care("pet")
    except Exception as exc:
        log(f"care mood: could not count the pat: {exc}")


def care_mood_settings(values):
    """Home's robot.mood.* settings into the care mood rule."""
    try:
        care_mood_unit.DEFAULT.settings(values)
    except Exception as exc:
        log(f"care mood: could not keep the rule: {exc}")


def note_bearing(now, state):
    """One daemon state reading into the bearing history, through the shared wake_bearing seam (the watch polls again in about a second, so a read that came back empty is not retried here)."""
    wake_bearing.sample(wake_bearing.ReachyDoa(lambda: state), BEARINGS, now, tries=1)


def motor_torque(ids, on):
    """Torque on or off for the named motors, through the robot SDK (the daemon has no per-motor call)."""
    code = ("from reachy_mini import ReachyMini\n"
            "with ReachyMini(connection_mode='localhost_only', media_backend='no_media', log_level='ERROR') as r:\n"
            f"    r.{'enable' if on else 'disable'}_motors(ids={list(ids)!r})\n")
    subprocess.Popen([daemon_link.apps_python(), "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def state_hook():
    """What each daemon state reading feeds: the bearing history, and the stall release when AGENT_STALL_RELEASE=1."""
    if os.environ.get("AGENT_STALL_RELEASE", "").strip() != "1":
        return note_bearing
    import stall_watch

    def change(ids, on):
        log(f"stall release: torque {'back on' if on else 'off'} for {', '.join(ids)}")
        motor_torque(ids, on)

    watch = stall_watch.StallWatch(lambda ids: change(ids, False), lambda ids: change(ids, True), handling_watch.blocked)

    def use(now, state):
        note_bearing(now, state)
        watch.observe(state)

    return use


TOUCH = startup_lockout.TouchDetector()    # the kit's own antenna-touch reading, used in Home mode where the daemon's is switched off


SURVEY_POLL_S = 0.2          # how often the look-around child is checked while it runs
SURVEY_TIMEOUT_S = 180.0     # a look-around longer than this is stopped and read as it stands


def _as_text(data):
    """Bytes coming out of a pipe read as text, so a timed-out read can be kept like any other."""
    if data is None:
        return ""
    return data.decode(errors="replace") if isinstance(data, bytes) else data


def run_home_survey(stop=None):
    """One look-around in its own process: what home_survey.py reported, or what to do when it said nothing.

    stop() is asked about every 0.2 s while the child runs; when it says True the child is terminated and the result
    reports why. The pipes are read in the same loop, so a full buffer never blocks the child."""
    python = daemon_link.apps_python()
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        proc = subprocess.Popen([python, "-u", os.path.join(here, "home_survey.py")], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
    except Exception as ex:
        log(f"the look-around did not start ({ex}). Check that {python} exists on this robot, then set AGENT_REACHY_PYTHON.")
        return {"stopped": "home", "sent": 0}
    out = err = ""
    finished = False
    woke = False
    deadline = time.monotonic() + SURVEY_TIMEOUT_S
    while True:
        try:
            out, err = proc.communicate(timeout=SURVEY_POLL_S)
            finished = True
        except subprocess.TimeoutExpired as ex:
            out, err = _as_text(ex.output), _as_text(ex.stderr)
        if stop is not None and stop():
            woke = True
            break
        if finished or time.monotonic() >= deadline:
            break
    if not finished:
        try:
            proc.terminate()
            out, err = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, err = proc.communicate()
    _append(os.path.join(KIT, "home.log"), (err or "").rstrip() + "\n")
    if woke:
        log("the look-around stopped where she stood: she heard her name")
        return {"stopped": "called", "sent": 0}    # the shared word for "she heard her name": the look-around stays due
    line = next((row for row in (out or "").splitlines() if row.startswith("SURVEY ")), None)
    if line is None:
        log(f"the look-around printed no result (exit {proc.returncode}); read ~/maipai-agent/home.log for why")
        return {"stopped": "home", "sent": 0}
    try:
        return json.loads(line[len("SURVEY "):])
    except ValueError as ex:
        log(f"the look-around result could not be read ({ex}). Run home_survey.py by hand to see what it says.")
        return {"stopped": "home", "sent": 0}


def startup_app():
    """The app the robot starts on wake (Pollen's daemon config), chat by default."""
    try:
        with open(os.path.expanduser("~/.config/reachy_mini/daemon_config.json")) as f:
            return json.load(f).get("startup_app") or "reachy_mini_conversation_app"
    except Exception:
        return "reachy_mini_conversation_app"


def set_volume_now():
    """Set the speaker volume right away, waiting up to 20 s for the daemon."""
    for _ in range(10):
        try:
            post("/api/volume/set", {"volume": int(VOLUME)}, timeout=3)
            return True
        except Exception:
            time.sleep(2)
    log("could not set the volume before the app started")
    return False


def set_owner_volume(text):
    """Home asked for a volume by voice: set the speaker now, keep it as the owner level (agent.env) and end any running hold."""
    global VOLUME
    try:
        level = owner_volume.clamp_level(int(text))
    except ValueError:
        level = None
    if level is None:
        log(f"volume command ignored: {text!r}")
        return
    VOICE_VOLUME["at"] = time.monotonic()
    VOLUME = level
    try:
        post("/api/volume/set", {"volume": level}, timeout=5)
    except Exception as ex:
        log(f"could not set the volume to {level}: {ex}")
        return
    owner_volume.store(os.path.join(KIT, "agent.env"), level)
    log(f"volume set to {level} by voice command")


VOICE_VOLUME = {"at": -1.0}   # monotonic time of the last volume change the person asked for by voice
_HOLD = {"generation": 0}


def hold_volume(get_current, set_volume, target, *, clock=time.monotonic, sleep=time.sleep, delay=20.0,
                hold_s=120.0, interval=1.0, voice_at=lambda: -1.0, generation=lambda: 0, expected=None, note=None):
    """Keep the speaker volume at `target` for one wake.

    Waits `delay`, sets the volume once, then for `hold_s` seconds checks every `interval` and sets it again
    whenever it differs. Every interval uses the monotonic clock (the robot's wall clock can jump at boot).
    The hold ends early if the person changed the volume by voice after it started (their choice wins) or
    a newer wake started its own hold. Each reset is logged with the value found and the seconds into the hold.
    """
    note = note or (lambda msg: None)
    my_generation = generation() if expected is None else expected
    sleep(delay)
    start = clock()
    first = True
    while first or clock() - start < hold_s:
        if generation() != my_generation:
            return "superseded"
        if voice_at() >= start:
            note("volume hold ended: the volume was changed by voice")
            return "voice"
        try:
            cur = get_current()
            if first or cur != target:
                set_volume(target)
                note(f"volume set to {target} (was {cur}, {clock() - start:.0f}s into the hold)")
        except Exception as ex:
            note(f"could not set the volume: {ex}")
        first = False
        sleep(interval)
    return "done"


def set_volume_later(delay=20):
    """Start one 120 s volume hold after a wake; a new wake replaces the hold before it."""
    _HOLD["generation"] += 1
    mine = _HOLD["generation"]

    def run():
        hold_volume(
            lambda: get_json("/api/volume/current", timeout=3).get("volume"),
            lambda v: post("/api/volume/set", {"volume": int(v)}, timeout=5),
            int(VOLUME), delay=delay, voice_at=lambda: VOICE_VOLUME["at"],
            generation=lambda: _HOLD["generation"], expected=mine, note=log,
        )
    threading.Thread(target=run, daemon=True).start()


# ---------- wake cues ----------
SOUNDS = os.path.join(KIT, "sounds")
SOFT_WAKE = setting("AGENT_SOFT_WAKE", 1)        # 1 plays soft cue sounds while the robot gets ready
WAKE_ASSETS = [
    daemon_link.DAEMON_VENV + "/lib/python3.12/site-packages/reachy_mini/assets/wake_up.wav",
    daemon_link.APPS_VENV + "/lib/python3.12/site-packages/reachy_mini/assets/wake_up.wav",
]


def _tone(freq, secs, amp, rate=22050):
    """One soft bell-like note: a sine with a quick fade in and a long fade out."""
    n = int(secs * rate)
    out = []
    for i in range(n):
        t = i / rate
        env = min(1.0, t / 0.04) * math.exp(-3.2 * t / secs)
        out.append(amp * env * (math.sin(2 * math.pi * freq * t) + 0.25 * math.sin(4 * math.pi * freq * t)))
    return out


def _write_wav(path, samples, rate=22050):
    import struct
    import wave
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x)) * 32767)) for x in samples))


# No sound for listening or thinking (owner, 2027-01-01: "remove the tone playing, its distracting"). These files were made by
# the kits of 2026-12-31 and 2027-01-01 and are removed from a robot that still holds them.
OLD_SOUNDS = ("thinking.wav", "listening.wav", "thinking-ping.wav")


def make_sounds():
    """Write the cue sounds once: a faint low pulse, a soft rising chime, and the help call."""
    os.makedirs(SOUNDS, exist_ok=True)
    for name in OLD_SOUNDS:
        if os.path.exists(os.path.join(SOUNDS, name)):
            os.remove(os.path.join(SOUNDS, name))
    pulse = os.path.join(SOUNDS, "getting-ready.wav")
    chime = os.path.join(SOUNDS, "ready.wav")
    call = os.path.join(SOUNDS, "help.wav")
    if not os.path.exists(call):
        rest = [0.0] * int(0.15 * 22050)
        _write_wav(call, _tone(880, 0.5, 0.3) + rest + _tone(660, 0.5, 0.3) + rest + _tone(440, 0.9, 0.3))
    if not os.path.exists(pulse):
        _write_wav(pulse, _tone(262, 1.1, 0.10))
    if not os.path.exists(chime):
        gap = [0.0] * int(0.18 * 22050)
        a = _tone(659, 0.9, 0.22)
        b = _tone(988, 1.2, 0.22)
        mix = list(a)  # first note, then the second starts 0.18 s later
        second = gap + b
        n = max(len(mix), len(second))
        mix += [0.0] * (n - len(mix))
        second += [0.0] * (n - len(second))
        _write_wav(chime, [x + y for x, y in zip(mix, second)])


def _is_silent(path):
    import wave
    with wave.open(path) as w:
        data = w.readframes(w.getnframes())
    return not any(data)


def _record_hash(asset):
    """The package record's sha256 (base64, no padding) for this asset, or None when the record is not found."""
    import glob
    site = os.path.dirname(os.path.dirname(os.path.dirname(asset)))   # .../site-packages
    for rec in glob.glob(os.path.join(site, "reachy_mini-*.dist-info", "RECORD")):
        for line in open(rec):
            if line.startswith("reachy_mini/assets/wake_up.wav,sha256="):
                return line.split("sha256=")[1].split(",")[0].strip()
    return None


def _sha(path):
    import base64
    import hashlib
    return base64.urlsafe_b64encode(hashlib.sha256(open(path, "rb").read()).digest()).rstrip(b"=").decode()


def restore_wake_sound(assets=None, keep=None, note=None):
    """Put Pollen's own wake tone back where an earlier kit silenced it. Returns how many files it restored.

    The saved original must not be silent and must match the package record; a file is replaced by writing a new one and
    renaming it over the asset, so the uv cache's hard link is never written through.
    """
    assets = WAKE_ASSETS if assets is None else assets
    keep = keep or os.path.join(KIT, "wake_up.wav.original")
    note = note or log
    restored = 0
    for path in assets:
        try:
            if not os.path.exists(path) or not _is_silent(path):
                continue
            if not os.path.exists(keep):
                note(f"wake tone at {path} is silent and there is no saved original; reinstall the reachy_mini package to get it back")
                continue
            if _is_silent(keep):
                note(f"saved wake tone {keep} is silent, so it was not used")
                continue
            want = _record_hash(path)
            if want is not None and _sha(keep) != want:
                note(f"saved wake tone {keep} does not match the package record, so it was not used")
                continue
            tmp = path + ".kit-new"
            with open(keep, "rb") as src, open(tmp, "wb") as dst:
                dst.write(src.read())
            os.replace(tmp, path)
            restored += 1
            note(f"restored Pollen's wake tone at {path}")
        except Exception as ex:
            note(f"could not restore the wake tone {path}: {ex}")
    return restored


class ClipMonitor:
    """Says the canned clips (agent/clips) when the brain is down: asks the app every 2 s whether its brain is connected,
    lets clip_rules decide, and plays on a worker thread (a sound blocks until it ends)."""

    def __init__(self):
        import app_status
        import clip_rules
        self.status = app_status.backend_connected
        self.rules = clip_rules.ClipRules()
        self.pack = clip_rules.load_pack(os.path.join(KIT, "clips") if os.path.isdir(os.path.join(KIT, "clips")) else None)
        self.looks = clip_rules.LOOKS
        self.connected = None
        self.next_poll = 0.0
        self.polling = False
        self.speech_at = self.user_at = self.audio_at = None

    def heard(self, kind):
        t = time.monotonic()
        self.speech_at = t
        if kind == "user":
            self.user_at = t
        else:
            self.audio_at = t

    def _poll(self):
        try:
            self.connected = self.status()
        finally:
            self.polling = False

    def tick(self, app_running):
        t = time.monotonic()
        if t >= self.next_poll and not self.polling and app_running:
            self.next_poll = t + 2
            self.polling = True
            threading.Thread(target=self._poll, daemon=True).start()
        for clip_id, look in self.rules.observe(t, bool(app_running) and self.connected is not None, self.connected, self.speech_at, self.user_at, self.audio_at):
            path = self.pack.get(clip_id)
            log(f"clip {clip_id}")
            if path and os.path.exists(path):
                threading.Thread(target=play, args=(path,), daemon=True).start()
            else:
                log(f"clip {clip_id} is not in the pack on this robot; deploy again")
            self.speech_at = t   # the robot is about to talk
            if look:
                yield look


AGENT_OBJ = None
AGENT_LOOKS = queue.Queue()
AGENT_STATE = {"asleep": None, "eyes": False}
EYES_DEVICE = []     # the eyes board object once main() has made it, so the state report can say whether the face is really there


def start_agent(eyes, clip_pack):
    """Start the body agent API on its own thread. Only the brain computer and the admin addresses may call it."""
    global AGENT_OBJ
    import agent_api
    allowed = {"127.0.0.1"} | set(os.environ.get("MAIPAI_REACHY_HUB_ADDRESS", "").split()) | set(os.environ.get("MAIPAI_REACHY_ADMIN_ADDRESSES", "").split())
    known = {fam for fam, _look, _names in FAMILIES}

    def set_look(name):
        if name not in known or not eyes.ok:
            return False
        AGENT_LOOKS.put(name)
        return True

    def play_clip(name):
        return play_clip_id(clip_pack, name)

    AGENT_OBJ = agent_api.Agent(set_look, play_clip, lambda: dict(AGENT_STATE, eyes=eyes.ok), allowed)
    srv = agent_api.make_server(AGENT_OBJ)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    log(f"body agent on port {srv.server_address[1]}")


def play_clip_id(pack, clip_id):
    log(f"clip {clip_id}")
    path = pack.get(clip_id)
    if not path or not os.path.exists(path):
        return False
    threading.Thread(target=play, args=(path,), daemon=True).start()
    return True


def start_discovery():
    """Listen for brain announcements without affecting the kit's main loop."""
    def loop():
        try:
            import socket
            import discovery
            import clip_rules
            rediscovery = discovery.Rediscovery()
            rediscovery.pair(os.environ.get("AGENT_BRAIN_INSTANCE", "").strip())
            clip_rules.load_pack(os.path.join(KIT, "clips") if os.path.isdir(os.path.join(KIT, "clips")) else None)
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("", discovery.PORT))
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                             socket.inet_aton(discovery.GROUP) + socket.inet_aton("0.0.0.0"))
            sock.settimeout(1.0)
            last_tick = time.monotonic()
            while True:
                before = rediscovery.address
                discovery.listen_once(sock, rediscovery)
                if before is None and rediscovery.address is not None:
                    log(f"brain heard at {rediscovery.address[0]}:{rediscovery.address[1]}")
                now = time.monotonic()
                if now - last_tick >= 10.0:
                    last_tick = now
                    for event in rediscovery.tick():
                        if event == ("lost",):
                            log("brain lost")           # said only to someone who talks to it
                        elif event[0] in ("found", "repoint"):
                            _, ip, port = event
                            log(f"brain {event[0]} at {ip}:{port}")
                            os.environ["AGENT_BRAIN_ADDRESS"] = ip
        except Exception as ex:
            log(f"discovery is off: {ex}")

    thread = threading.Thread(target=loop, name="brain-discovery", daemon=True)
    thread.start()
    return thread


def _wav_seconds_read(path):
    try:
        import wave
        with wave.open(path) as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        return 2.0


_WAV_SECONDS = {}        # path -> (mtime, seconds): a line said the moment the robot is lifted reads nothing from the card


def _wav_seconds(path):
    try:
        stamp = os.path.getmtime(path)
    except OSError:
        stamp = None
    known = _WAV_SECONDS.get(path)
    if known is None or known[0] != stamp:
        known = _WAV_SECONDS[path] = (stamp, _wav_seconds_read(path))
    return known[1]


def preload_lines(paths):
    """Learn the length of each line now, in both places it can live, so saying one later costs one call to the daemon."""
    for path in paths:
        for where in {path, home_clips.resolve(path, os.path.join(KIT, "clips"), os.path.join(KIT, "home-clips"))}:
            if os.path.exists(where):
                _wav_seconds(where)


def play(name):
    """Play one sound (sound_out.py: aplay on the robot's sink), but only when the speaker is free
    (speaker.py: help lines first, then the carry line, then Home, then the rest)."""
    path = home_clips.resolve(os.path.join(SOUNDS, name), os.path.join(KIT, "clips"), os.path.join(KIT, "home-clips"))   # Home's recording of a line, once synced
    safety = os.path.basename(path).startswith(("help", "line_help", "alarm"))     # an alarm goes through like a help line
    cut_in = os.path.basename(path).startswith(("line_carry", "move-carry", "move-tipped"))      # an answer to a hand: it takes the speaker from Home or a cue
    seconds = min(15.0, _wav_seconds(path) + 0.3)
    over_cue = cut_in and speaker.DEFAULT.holder_prio() == speaker.OTHER

    def go():
        if over_cue:
            sound_out.stop(post)         # the cue it cut off ends first
        media_words.mark_speaking(seconds)
        sound_out.play(path, log, seconds)      # returns when the sound has ended, so the speaker is held until then

    if not speaker.DEFAULT.play(speaker.SAFETY if safety else speaker.CUT_IN if cut_in else speaker.OTHER, name, go, ttl=seconds + 6):
        log(f"dropped {os.path.basename(path)}: the speaker is in use")


def play_async(name):
    """play() waits for the sound to end; callers that must not wait (the handling watch, help calls) use this."""
    threading.Thread(target=play, args=(name,), daemon=True).start()


class Cue:
    """A faint pulse every 2.5 s while the chat app starts, then one soft chime when it can hear you."""

    def __init__(self):
        self.stop = threading.Event()
        self.thread = None
        self.until = 0.0          # eyes pulse until then, or until ready

    def connecting(self, now):
        return now < self.until

    def pulse_level(self, now):
        """A very dim, slow breath: 0.06 to 0.20, one breath every 2.5 s."""
        return 0.06 + 0.14 * (0.5 + 0.5 * math.sin(2 * math.pi * now / 2.5))

    def begin(self):
        if not self.connecting(time.monotonic()):
            self.until = time.monotonic() + 45
        if not SOFT_WAKE or (self.thread and self.thread.is_alive()):
            return
        self.stop.clear()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _loop(self):
        end = time.monotonic() + 45
        while not self.stop.is_set() and time.monotonic() < end:
            play("getting-ready.wav")
            self.stop.wait(2.5)

    def ready(self):
        self.until = 0.0
        if not SOFT_WAKE:
            return
        was_running = self.thread is not None and self.thread.is_alive()
        self.stop.set()
        if was_running:
            time.sleep(0.3)
            play("ready.wav")

    def home_chime(self, name="ready.wav"):
        """Home brain option: one soft chime when Home hears you. No connecting cue runs here."""
        self.until = 0.0
        if not SOFT_WAKE:
            return False
        play(name)
        return True


CUE = Cue()


# Only a person's wake: an offer, a notice, a look-around or a restart woke nobody.
WOKE_BY = {"wake word": "wake_word", "antenna touch": "antenna", "look": "stare", "soft word": "soft_word"}


class HomeVoice:
    """The resident MaiPai Home voice client (home_client.py), for the Home brain option.

    It starts with the kit and stays up while the robot sleeps, so a wake starts no program:
    the kit says "wake" and the client opens the microphone and streams to Home. Its event
    lines reach the main loop as ("home", (word, rest)).
    """

    def __init__(self, events):
        self.events = events
        self.base = os.environ.get("AGENT_HOME_URL", "").strip().rstrip("/")   # Home's address, for the command channel
        self.proc = None
        self.active = False          # a conversation with Home is open
        self.tracing = False         # Home's turn trace is on for this conversation
        self.keep_words = False      # and Home allows this turn's lines to be written down
        self.woke_at = 0.0           # monotonic time of the last wake, for the hearing time in the log
        self.lines = queue.Queue()   # answers to a handling line request, as (seq, path)
        self._line_seq = 0
        self.settings = {}           # what Home set for the camera features; the client is another process, so it is told

    def features(self, update):
        """Pass Home's camera settings to the voice client, now and again whenever it is started."""
        self.settings.update(update)
        if self.proc and self.proc.poll() is None:
            self._say("features " + json.dumps(update))

    def body_command(self, item):
        """Pass a body command (a gesture) to the voice client, which holds the body helper. True when it was sent: only while a
        conversation is open and the client runs. The body is in the client's process, never in this one (a live bug, 2026-12-25)."""
        if not self.active or not self.proc or self.proc.poll() is not None:
            return False
        try:
            self.proc.stdin.write("body " + json.dumps(item) + "\n")
            self.proc.stdin.flush()
        except (OSError, ValueError):
            return False
        return True

    def line_arrived(self, rest):
        """One answer from the Home voice client: "<seq> <path>", the path empty when Home had no line for it."""
        seq, _, path = rest.strip().partition(" ")
        self.lines.put((seq.strip(), path.strip()))

    def live_line(self, event, timeout=1.0):
        """Ask Home for a line recorded for this moment of being handled and wait briefly for its file, or None."""
        self._line_seq += 1
        seq = str(self._line_seq)
        self.lines = queue.Queue()               # nothing left over from an earlier event
        self._say(f"handling {seq} {event}")
        deadline = time.monotonic() + timeout
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                return None
            try:
                got = self.lines.get(timeout=left)
            except queue.Empty:
                return None
            if got[0] == seq:
                return got[1] or None            # an answer to another event is dropped, and an empty path means none

    def start(self):
        if self.proc and self.proc.poll() is None:
            return
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(KIT, "home.log"), "a") as err:      # the child keeps its own copy of the handle
            self.proc = subprocess.Popen(
                [sys.executable, "-u", os.path.join(here, "home_client.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=err, text=True, bufsize=1, cwd=KIT)
        threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()
        log("Home voice client started")
        if self.settings:
            self._say("features " + json.dumps(self.settings))

    def _read(self, proc):
        for line in proc.stdout:
            word, _, rest = line.strip().partition(" ")
            if word == "LINE":
                self.line_arrived(rest)          # an answer to a handling line request, waited for by live_line()
            elif word:
                self.events.put(("home", (word, rest)))
        if proc is self.proc:
            self.events.put(("home", ("CLOSED", "the Home voice client stopped; the kit starts it again at the next wake. "
                                                "Its own messages are in ~/maipai-agent/home.log")))

    def _say(self, word):
        self.start()                 # a client that died is started again here
        try:
            self.proc.stdin.write(word + "\n")
            self.proc.stdin.flush()
        except (OSError, ValueError) as ex:
            log(f"could not reach the Home voice client: {ex}. It is started again at the next wake.")

    room = None                 # the listener's room numbers for this wake word, set just before wake(); memory only, never logged
    woke_by = None              # who woke it, set just before wake(); Home answers the first line after a person's wake without the name

    def wake(self, since=None, bearing=None):
        """bearing: degrees to face, heard while the wake word was said (wake_bearing.py); the client turns the head there."""
        self.active = True
        self.woke_at = since or time.monotonic()
        by, self.woke_by = self.woke_by, None
        room, self.room = self.room, None
        words = ["wake"] + ([] if bearing is None else [f"{bearing:.1f}"]) + ([f"by={by}"] if by else [])
        if by == "wake_word" and room:
            words.append("room=" + json.dumps(room, separators=(",", ":")))
        self._say(" ".join(words))

    trying = False              # a retry is out: Home has not answered yet, and the wake listener still has the microphone

    def reconnect(self):
        """A retry while Home is away. The client connects first; the microphone stays with the wake listener until ANSWERED."""
        self.trying = True
        self.woke_at = time.monotonic()
        self.woke_by = None
        self._say("reconnect")

    def mic(self):
        """The wake listener has let the microphone go: the client may open it."""
        self._say("mic")

    def confirmed(self, bearing=None):
        """The wake word was heard during a quiet wake: it is a real wake. The client shows the listening signs and tells Home,
        with the bearing the word was heard at when there is one."""
        self._say("confirmed" if bearing is None else f"confirmed {bearing:.1f}")

    def sleep(self):
        self.active = self.trying = False
        self._say("sleep")

    def said(self, text):
        """The robot said this line by itself (an announce). The client tells Home now, or in the hello of the next wake."""
        self._say(reply_listen.said_command(text))


# Wakes no person asked for: a lost Home is not announced to them.
NOBODY_ASKED = ("revive", "resume", "announce", "question asked", "soft word", "look")
SEARCH_PAUSE = threading.Event().wait      # the pause between the steps of the antenna wave
SEARCH_WAVE_EVERY_S = 3.0     # while Home is away the antennas wave this often, so it is plain that it is trying (owner, 2027-01-01)
UNSPOKEN = ("brain.back",)   # never said aloud (owner, 2027-01-01): "I cannot connect" is only an answer to someone talking
RECONNECT_S = 120.0          # how long a dropped Home connection is retried before the robot lies down
RECONNECT_FIRST_S, RECONNECT_EVERY_S = 5.0, 8.0
REST_SOUND_LOG = os.environ.get("AGENT_REST_SOUND_LOG") == "1"     # log-only: a short loud sound at rest is named in the log, nothing moves
REST_NOD_RAD = math.radians(9.0)       # a resting nod dips the head this far and returns (the body's own nod is the same size)
REST_TILT_RAD = math.radians(8.0)      # a resting perk tilts the head this far and returns
REST_GESTURE_S = 0.4                   # each half of a resting gesture
SWAY_S = 3.0                 # one slow look to the side while retrying
LIFT_S = 10.0                # a wake's head lift takes this long to show in the pose
DROPPED = ("the voice session stopped (Connection", "Home closed the voice connection")


POWER_FILE = "/tmp/maipai-power.json"      # written by governed_daemon.PowerWatch inside Pollen's daemon
POWER_CHECK_S = 15.0
POWER_STALE_S = 60.0
POWER_WORDS = {"plugged": "plugged in", "battery": "on battery", "low": "low battery, plug it in"}


SPEECH_QUIET_S = 3.0      # speech the microphone array heard this recently counts as someone talking
SYSTEM = home_report.System(motor_temperature_reader=thermal_shed.read_motor_temperatures)


def read_power(path=None, now=None):
    """The voltage reading, or None when there is none or it is old."""
    try:
        with open(path or POWER_FILE) as f:
            data = json.load(f)
        return data if (time.time() if now is None else now) - float(data["at"]) <= POWER_STALE_S else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def power_change(seen, path=POWER_FILE, now=None):
    """(state, line): the power state now, and one log line when it changed since `seen`. A missing or old file changes nothing."""
    try:
        with open(path) as f:
            data = json.load(f)
        state, volts, at = data["state"], float(data["volts"]), float(data["at"])
    except (OSError, ValueError, KeyError, TypeError):
        return seen, None
    if (time.time() if now is None else now) - at > POWER_STALE_S or state not in POWER_WORDS or state == seen:
        return seen, None
    return state, f"power: {POWER_WORDS[state]} ({volts:.1f} V at the motors)"


RESUME_WINDOW_S = 90.0   # a revive this soon after the agent started is the robot still sitting up from before a restart: no wake-up move or chime
STILL_S = 10.0          # head up and motionless this long: something that should be moving it is not (awake it always breathes: home_body.idle_at)
STILL_RAD, STILL_M = 0.01, 0.001


class Stillness:
    """How long the head and antennas have not moved. A robot sitting up without moving looks dead."""

    def __init__(self):
        self.seen = None
        self.since = None

    def update(self, now, state):
        pose = state.get("head_pose") or {}
        values = [pose.get(k, 0.0) for k in ("roll", "pitch", "yaw")] + list(state.get("antennas_position") or [])
        height = pose.get("z", 0.0)
        if (self.seen is None or len(values) != len(self.seen[0]) or abs(height - self.seen[1]) > STILL_M
                or any(abs(a - b) > STILL_RAD for a, b in zip(values, self.seen[0]))):
            self.seen, self.since = (values, height), now
        return now - self.since


def carry_line_must_wait(comp, spk=None):
    """True while a carry line cannot be said: a help line has the speaker, or Pollen's chat app (which takes no lease) is running.

    It cuts in on Home's turn and on a cue (speaker.CUT_IN), so neither of those makes it wait."""
    spk = spk or speaker.DEFAULT
    return bool((spk.holder_prio() or 0) >= speaker.SAFETY or (getattr(comp, "home", None) is None and comp.app_running))


MUTE_SETTLE_S, MUTE_REPLY_S, MUTE_RETRY_S = 2.0, 8.0, 15.0   # mute: least and longest wait for the reply, then retry
MOTOR_REST_QUIET_MIN = 1.0     # a hot motor lies down, motors off, after this much quiet


def quiet_sleep_minutes():
    """Warm awake idle gets a shorter quiet window so it can cool in sleep; a hot motor gets the shortest."""
    if thermal_shed.SHED.motor_hot:
        return min(AUTO_SLEEP_MIN, MOTOR_REST_QUIET_MIN)
    return AUTO_SLEEP_MIN / 2 if thermal_shed.SHED.gestures_suspended else AUTO_SLEEP_MIN


CHANNEL_WAIT_S = 20.0     # how long Home's channel waits for its turn on the worker


CHANNEL_BEAT_S = 10.0     # heartbeats sent while a long command holds Home's channel thread


class Companion:
    """Boot to chat, auto-sleep after quiet, and wake on "Hey Reachy"."""

    home = None                       # a HomeVoice when the brain option is Home
    handling = None                   # watches for a fall or a lift (handling_watch), None when off
    stillness = None                  # set at start-up: watches for a robot sitting up and not moving
    survey = None                     # a survey.Trigger, set in __init__
    stuck = 0                         # recoveries tried since it last moved
    moves = 0                         # moving readings seen since the last recovery
    heard_at = None                   # monotonic time the last wake word was read from the listener
    antenna_at = 0.0                  # monotonic time of the last antenna touch, for the appstart follow-up
    reconnect_until = None            # monotonic deadline while a dropped Home connection is retried
    retry_at = 0.0                    # next reconnect attempt (monotonic)
    listener_retry_at = 0.0           # no listener restart before this monotonic deadline
    listener_began = 0.0              # monotonic time the running listener started
    listener_fails = 0                # listeners in a row that died within a minute of starting
    wstats = None                     # wake_stats.WakeStats: the hourly counters (built on first use)
    overheard_cfg = None              # OverheardSettings (commons presence/overheard_wire): robot.overheard.*, on unless Home turns it off

    @property
    def overheard_on(self):
        return self._overheard().enabled

    @property
    def overheard_window(self):
        return self._overheard().window_s

    def _overheard(self):
        if self.overheard_cfg is None:
            from maipai_bot_host.presence.overheard_wire import OverheardSettings
            self.overheard_cfg = OverheardSettings()
        return self.overheard_cfg
    quiet_values = None               # household.quiet_hours.* as Home last sent them
    soft = None                       # commons SoftWord, made at first use (_soft)
    soft_hit = None
    pending_overheard = None          # (meta, pcm) the look wake hands to the Home voice connection
    sway = None                       # [yaw, pitch, side] of the gentle movement while reconnecting
    reconnect_since = 0.0             # when the last failed wake or drop started the retries
    told_away = False                 # we said Home is unreachable and have not yet said it is back
    asked = False                     # a person woke the open session (a retry of ours did not)
    last_line = {}                    # line id -> the recording said last, so it is not said twice running
    busy = None                       # the thread doing a wake or sleep
    local = None                      # LocalCommands when AGENT_LOCAL_COMMANDS=1: time, timer, volume, stop with no Home
    home_gone = False                 # the last thing known about Home: not answering
    check_away = False                # the check-in itself found Home gone, so it will also say when it is back
    swayed_until = 0.0                # monotonic time the last sway move ends
    head = head_control.HeadController(head_control.NeverHolding, None, (0.0, 0.0), arbiter=head_control.arbiter())    # the head's one owner, asked for the sway
    looking = False                   # True while a look-around runs: the wake listener keeps listening then
    soft_check_open = False
    _worker_lock = threading.Lock()

    def __init__(self):
        self.app = startup_app()
        self.booted = BOOT_TO_CHAT and uptime() < 300
        self.stillness = Stillness()
        self.started, self.resumed = time.monotonic(), False      # a restart while awake resumes quietly (see _revive)
        # Monotonic on purpose: the robot has no clock battery, so the clock can jump
        # forward an hour when the network sets it, which once put it to sleep at boot.
        self.last_talk = time.monotonic()
        self.app_running = False
        self.next_app_poll = 0.0
        self.busy = None              # thread doing a wake or sleep
        self.listener = None          # wake listener subprocess
        self.wake_q = queue.Queue()
        self.name_q = queue.Queue()       # NAME <score> lines: the robot's name heard in a sentence (soft wake word)
        self.cooldown = 0.0
        self.soft_check_open = False
        self._soft_check_lock = threading.Lock()
        # A crash may have left the microphone released: count it as ours so
        # the first tick hands it back unless the robot is asleep.
        self.mic_borrowed = True
        self.retry_at = 0.0
        self.return_at = 0.0          # no microphone hand-back retry before this time
        self.survey = survey.Trigger()

    def _quiet_check_lock(self):
        lock = getattr(self, "_soft_check_lock", None)
        if lock is None:
            lock = self._soft_check_lock = threading.Lock()
        return lock

    def activity(self):
        self.last_talk = time.monotonic()

    _posture = None               # posture.Posture, read from disk on first use
    muted_at = None               # monotonic time a mute arrived; None for one kept from before a restart
    mute_retry_at = 0.0           # no second attempt at lying down before this

    @property
    def posture(self):
        if self._posture is None:
            self._posture = posture_store.Posture(os.path.join(KIT, posture_store.FILE), log=log)
        return self._posture

    def posture_settings(self, values):
        """What Home says about how to sit (posture.py), kept across a restart."""
        changed = self.posture.apply(values)
        if posture_store.LIVELINESS_KEY in changed and self.home is not None:
            self.home.features({"liveliness": self.posture.liveliness})
        if posture_store.MUTED_KEY in changed:
            self.muted_at, self.mute_retry_at = time.monotonic() if self.posture.muted else None, 0.0
            log("muted: lying down, microphone and camera off" if self.posture.muted else "unmuted: listening again")

    def mute_tick(self, now, asleep, daemon_ok):
        """Muted: no wake listener, no conversation, no camera, head down. Safe to run every tick."""
        self.booted, self.reconnect_until = False, None
        self.reply_answered()
        if self.listener:
            self.stop_listener()
            self.return_mic()
        while not self.wake_q.empty():
            self.wake_q.get()
        if not daemon_ok or asleep is None or (self.busy and self.busy.is_alive()):
            return
        active = self.home is not None and (self.home.active or getattr(self.home, "trying", False))
        if not (active or self.resting is not None or not asleep):
            return
        if active and self.muted_at is not None:      # let the reply that says "muted" finish, but not for long
            talking = self.voice_state in ("thinking", "speaking") or speaker.DEFAULT.busy()
            waited = now - self.muted_at
            if waited < MUTE_SETTLE_S or (talking and waited < MUTE_REPLY_S):
                return
        if now < self.mute_retry_at:
            return
        self.mute_retry_at = now + MUTE_RETRY_S
        self._run(self._mute_down)

    def _mute_down(self):
        if not self.posture.muted:
            return
        if self.home is None:
            return self._sleep()
        if self._app_state() in ("running", "starting"):
            try:
                post("/api/apps/stop-current-app", timeout=60)
            except Exception as ex:
                log(f"muted, but could not stop the running app: {ex}. Trying again shortly.")
        self.app_running = False
        if self.handled:               # picked up or lying down: end the conversation, never move the head
            self._end_rest()
            return self.home.sleep()
        self._sleep_home("muted")

    reply_window = None           # the shared reply window (commons speech.reply_window), made on first use

    def reply_expected(self, rest):
        """The voice client's LISTEN line: the robot asked a question and it has been heard to its end. Stay in the
        conversation, microphone open and no wake word needed, until the window closes or the person answers."""
        seconds = reply_listen.listen_seconds(rest)
        if seconds is None:
            return False
        self.reply_window = self.reply_window or reply_listen.ReplyWindow()
        self.reply_window.open(time.monotonic(), seconds)
        self.last_talk = time.monotonic()
        log(f"the robot asked a question: listening for the answer for {seconds:g} s, no wake word needed")
        return True

    wake_waiting = None               # "woken", then "listening": a "Hey Reachy" nobody has followed with a word yet
    wake_history = ()                 # (kind, monotonic): how recent wakes ended, "s" silent or "h" heard, for the wake bar

    def note_wake(self, why):
        self.wake_waiting = "woken" if why == "wake word" else None

    def _note_wake_end(self, kind):
        self.wake_waiting = None
        if not self.wake_history:
            self.wake_history = deque(maxlen=20)
        self.wake_history.append((kind, time.monotonic()))

    def reply_answered(self):
        """The person spoke: the wait for an answer is over."""
        if self.wake_waiting:
            self._note_wake_end("h")
        if self.reply_window is not None:
            self.reply_window.close()

    def reply_waiting(self):
        """True while an answer is awaited. The idle clock stays fresh meanwhile, so nothing sends the robot to sleep or rest."""
        if self.reply_window is None or not self.reply_window.waiting(time.monotonic()):
            return False
        self.last_talk = time.monotonic()
        return True

    def asked_aloud(self, text):
        """An announce the robot said by itself ended as a question (called from Home's channel thread). True when it listens."""
        return bool(self._run_wait(self._listen_for_answer, text))

    def _listen_for_answer(self, text):
        """An announce the robot said by itself ended as a question: Home is told what was said and a conversation is opened
        (or kept open) for the answer. True when it listens."""
        if not reply_listen.expects_reply(text) or self.home is None or self.handled or self.posture.muted:
            return False
        self.home.said(text)                 # before the wake, so a new conversation carries it in its hello
        if not self.home.active:
            self._wake_home("question asked")
        self.reply_window = self.reply_window or reply_listen.ReplyWindow()
        self.reply_window.open(time.monotonic())
        self.last_talk = time.monotonic()
        log("the announce asked a question: listening for the answer, no wake word needed")
        return True

    _pending_work = None      # wake and sleep work accepted and not yet started, oldest first
    _running_work = None      # (fn, args) the worker is running now
    _draining = False         # a worker owns the queue (set and cleared under _worker_lock)

    def _run(self, fn, *args):
        """Keep accepted wake and sleep work in order, with one worker draining it. The same work twice in a row runs once."""
        with self._worker_lock:
            if self._pending_work is None:
                self._pending_work = deque()
            latest = self._pending_work[-1] if self._pending_work else self._running_work
            if latest != (fn, args):
                self._pending_work.append((fn, args))
            if not self._draining:
                self._draining = True
                self.busy = threading.Thread(target=self._drain_work, args=(), daemon=True)
                self.busy.start()
            return True

    def _drain_work(self):
        while True:
            with self._worker_lock:
                if not self._pending_work:
                    self._draining, self._running_work = False, None
                    return
                self._running_work = fn, args = self._pending_work.popleft()
            try:
                fn(*args)
            except Exception as exc:
                log(f"Agent work failed: {exc}. Check agent.log; queued work will continue.")

    def _run_wait(self, fn, *args, timeout=CHANNEL_WAIT_S):
        """For another thread (Home's channel): run fn in the worker's turn and give back what it returned.
        After `timeout` the caller goes on with None; the work stays queued and still runs."""
        if threading.current_thread() is self.busy:
            return fn(*args)
        done, out = threading.Event(), {}

        def work():
            try:
                out["value"] = fn(*args)
            except Exception as exc:
                out["error"] = exc
            finally:
                done.set()

        self._run(work)
        if not done.wait(timeout):
            log(f"Agent work is still waiting after {timeout:g} s; it runs when the current step ends.")
        if "error" in out:
            raise out["error"]
        return out.get("value")

    def stock_tick(self):
        """The stock app check never holds the wake and sleep worker."""
        with self._worker_lock:
            worker = getattr(self, "stock_worker", None)
            if self.home is None or (worker and worker.is_alive()) or not STOCK_GUARD.due():
                return
            self.stock_worker = threading.Thread(target=STOCK_GUARD.tick, name="stock-check", daemon=True)
            self.stock_worker.start()

    def _wake_and_chat(self, why):
        """Start the chat app; it plays Pollen's own wake-up move from the sleep pose."""
        if self.home is not None:
            return self._wake_home(why)
        if self.posture.muted:
            return log(f"muted: not starting the chat app ({why})")
        log(f"waking up ({why})")
        if self.handled:
            log("held or lying down: not starting the chat app until it is standing again")
            return
        # The sleep pose leaves the motors disabled. Enable them before doing
        # the slower app startup path so the head can begin its wake move now.
        try:
            if enable_wake_motors():
                log("wake motors enabled")
        except Exception as ex:
            log(f"could not enable wake motors: {ex}")
        self.stop_listener()
        self.return_mic()
        # Lift the head now, once the daemon has the sound card back for its tone. The chat
        # app takes about 4 s to load, then blocks about 2 s on its own wake move when it
        # still finds the sleep pose; with the head already up it skips that move.
        try:
            post("/api/move/play/wake_up")
            log("head lift started")
        except Exception as ex:
            log(f"could not start the head lift: {ex}. The chat app does it when it starts.")
        self.cooldown = time.monotonic() + 60
        self.cue_begin()
        if self._app_state() not in ("running", "starting"):
            set_volume_now()   # before the app starts, so its first sound is at our volume
            try:
                post(f"/api/apps/start-app/{self.app}")
                log(f"started {self.app}")
            except Exception as ex:
                log(f"could not start {self.app}: {ex}. Touch an antenna to start it.")
        self.app_running = True
        self.last_talk = time.monotonic()
        set_volume_later()

    def _wake_home(self, why):
        """Home brain option: no chat app. The resident client opens the microphone and streams to Home."""
        if self.posture.muted:
            return log(f"muted: not waking ({why}). Turn Muted off in the robot's settings in MaiPai Home.")
        self.rest_before_soft = self.resting if why == "soft word" else None    # a dropped quiet wake goes back to it
        self._end_rest()
        mind_tap.event("sense", "wake", why)
        offline = self.local is not None and self.home_gone and why not in ("revive", "resume")
        if why == "soft word":
            log("waking up (soft word): quiet, no sound and no head move, until MaiPai Home says the words were for the robot")
        else:
            log(f"waking up ({why}), " + ("MaiPai Home is away: local commands" if offline else "MaiPai Home answers"))
        self.asked = not offline and why not in NOBODY_ASKED
        self.note_wake(None if offline else why)
        move = not (GUARD.faulted or self.handled or why == "soft word")   # stuck, held or fallen: it still hears and answers, without moving; a soft word lifts the head only once Home takes it up
        if why != "soft word":
            with self._quiet_check_lock():
                self.soft_check_open = False
        if move:
            try:
                enable_wake_motors()
            except Exception as ex:
                log(f"could not enable wake motors: {ex}")
        if why == "soft word":
            self.soft_until = time.monotonic() + SOFT_WINDOW_S    # a quiet wake: the listener keeps hearing "Hey Reachy" beside Home's client (dsnoop is shared)
        else:
            self.stop_listener()          # the wake listener holds the microphone until here
        listening_pose = move and not self.last_asleep and why in ("wake word", "antenna touch")
        if listening_pose:
            try:
                post("/api/move/goto", {"antennas": [0.25, -0.25], "duration": 0.3})
                log("listening antennas up (wake)")
            except Exception as ex:
                log(f"could not raise listening antennas: {ex}. The wake still continues.")
        if not offline:
            bearing = BEARINGS.at_wake(self.heard_at) if why == "wake word" and self.heard_at else None
            if why == "wake word":
                log("wake word came from " + ("no clear direction" if bearing is None else f"{bearing:.0f} degrees (left is positive)"))
            since = self.heard_at if why == "wake word" else None
            if why == "soft word":
                bearing = BEARINGS.at_wake(time.monotonic())      # where the words came from, for when Home answers
            self.home.woke_by = WOKE_BY.get(why)
            if why == "wake word":
                self.home.room, self.heard_room = self.heard_room, None
            self.home.overheard, self.pending_overheard = (self.pending_overheard if why in ("look", "soft word") else None), None
            self.home.wake(since) if bearing is None else self.home.wake(since, bearing)   # hearing starts now; it does not wait for the head
            self.app_running = True
        if why != "soft word":
            threading.Thread(target=self._camera_back, daemon=True).start()
        try:
            if move and not listening_pose and why not in ("resume", "look"):      # the head is already up
                post("/api/move/play/wake_up")
        except Exception as ex:
            log(f"could not start the head lift: {ex}. The robot still hears you.")
        self.cooldown = time.monotonic() + 15
        self.last_talk = time.monotonic()
        set_volume_now()
        if offline:
            self.person_asked = why not in NOBODY_ASKED
            self._local_command()

    person_asked = True           # the last wake with Home away came from a person, not overheard talk or our own retry

    def _local_command(self):
        """A wake with Home away: one command from the fixed list, answered on the robot. Retries go on meanwhile."""
        now = time.monotonic()
        self.reconnect_until, self.retry_at, self.sway = now + RECONNECT_S, now + RECONNECT_FIRST_S, None
        self.reconnect_since = now
        first = not self.told_away
        if first and self.person_asked:
            self.told_away = True
            self.say_clips(["brain.lost"])      # said before listening, so it does not hear itself
        answer = self.local.handle(self.local.listen())
        if answer is None:
            if not first and self.person_asked:  # one line a try, never for overheard talk
                self.say_clips(["brain.retry"])
            return
        name, clips = answer
        log(f"local command: {name}")
        self.say_clips(clips)
        if name == "stop":
            if self.alarm is not None and self.alarm.on_spoken("stop"):
                return                    # during an alarm "stop" tells Home somebody heard it; only Home ends the alarm
            self._sleep_home("asked to stop", 1.0)
    def survey_tick(self, now, asleep):
        """Start a look-around when one is due. True when one started, so the caller skips the rest of the tick."""
        busy = self.busy and self.busy.is_alive()
        if not (SURVEY and self.home is not None and self.handling is not None and not self.handled
                and not GUARD.faulted and not busy):
            return False
        if self.reply_waiting():
            return False                  # the robot asked a question: a look-around would close the conversation
        why = self.survey.due(now, time.monotonic() - self.last_talk)
        if why is None:
            return False
        self._run(self._survey, why, asleep)
        return True

    def _survey(self, why, asleep):
        log(f"{why}: looking around the room")
        self.looking = True
        try:
            self._look(why, asleep)
        finally:
            self.looking = False

    def _look(self, why, asleep):
        # The head is up from here on: she listens all the way through. The sound card is shared (dsnoop), so the
        # listener runs beside Home's client and the camera, and the microphone is not borrowed from the daemon.
        self.start_listener(borrow=False)
        if self.home.active:
            self.home.sleep()
            self.app_running = False
            time.sleep(3)              # the body helper needs a moment to give the head back before anything moves it
        try:
            enable_wake_motors(lift=asleep, wanted=lambda: self.looking and not self.handled and not GUARD.faulted)
        except Exception as ex:
            log(f"could not wake for the look-around: {ex}. The camera looks from wherever the head is.")
        self._camera_back()
        result = run_home_survey(self._heard_name)
        log(survey.describe(result))
        self.survey.done(time.monotonic(), result)
        heard = None
        while not self.wake_q.empty():
            heard = self.wake_q.get()
        if heard:                  # only her name wakes and ends the look-around; other talk only slows it (it may be a television)
            self.heard_at = time.monotonic()
            self._wake_home("wake word")
        elif not self.handled:
            try:
                sleep_sound.go_to_sleep(post, VOLUME, SLEEP_SOUND_VOLUME)
            except Exception as ex:
                log(f"could not lower the head after the look-around: {ex}. It lies down at the next auto-sleep.")
        self.cooldown = time.monotonic()          # no gap: the listener keeps listening right after a look-around

    def _heard_name(self):
        """Asked while the look-around runs: restart a listener that died (listener_retry_at applies); True when a WAKE line waits."""
        self.start_listener(borrow=False)
        return not self.wake_q.empty()

    def _camera_back(self):
        """Lending the microphone to the wake listener also closes the camera. Take both back the moment we wake."""
        if not self.mic_borrowed:
            return
        try:
            post("/api/media/acquire")
            self.mic_borrowed = False
            log("camera back")
        except Exception as ex:
            log(f"could not get the camera back: {ex}. It comes back with the body helper.")

    def cue_begin(self):
        """Start the connecting cue. Home has no chat app to wait for, so its wakes never pulse."""
        if self.home is not None:
            return False
        CUE.begin()
        return True

    def home_hearing(self):
        """Home hears the microphone. No sound here: listening is shown by the pose and the cyan eyes (listening_sign)."""
        CUE.until = 0.0
        if self.wake_waiting == "woken":
            self.wake_waiting = "listening"

    def talking(self):
        """True while something holds the conversation: Pollen's chat app or a Home session."""
        if self.home is not None and self.home.active:
            return True
        return self._app_state() in ("running", "starting")

    resting = None                # when rest began (time.monotonic): head up, conversation closed, watching for a look
    rest_before_soft = None       # the rest a quiet wake interrupted, given back when Home says the words were not for the robot
    watcher = None                # stare_watch.py, running only while resting
    watcher_retry_at = 0.0
    rest_sway_at = 0.0
    stare_heard = False           # the watcher saw a held look; the next tick acts on it
    face_samples = None           # (time, face in view) from the watcher, drained by the next rest tick
    rest_notice = None            # the shared arrival rule (commons presence.rest_notice), made on first use

    def _quiet(self, why, settle=0.3):
        """A quiet spell ended the conversation. With look to wake on, rest head up and watch; otherwise sleep."""
        if self.wake_waiting == "listening":   # woken, Home heard the room, and nothing was said: likely a false wake
            self._note_wake_end("s")

        on = body_features.BodyFeatures.stare[0] and not body_features.BodyFeatures.camera_off
        if not on or self.home is None or self.handled or GUARD.faulted or self.reconnecting():
            return self._sleep_home(why, settle)
        log(f"{why}: resting with the head up, watching for a look")
        self.home.sleep()
        self.app_running = False
        self.stare_heard = False
        self.rest_notice_reset()
        self.resting = time.monotonic()

    def _end_rest(self):
        if self.resting is None:
            return
        self.resting, self.stare_heard = None, False
        self.rest_notice_reset()
        self.stop_watcher()

    def rest_notice_reset(self):
        """Whoever is in view after a break in watching may have been there all along: forget the presence history."""
        self.face_samples = []
        if self.rest_notice is not None:
            self.rest_notice.reset()

    def rest_notice_tick(self, now, asleep):
        """A person came into view after nobody was there: one perk, through the same rest gesture path as Home's notify_gesture."""
        samples, self.face_samples = self.face_samples or [], []
        if REST_NOTICE not in ("1", "log"):
            return
        if self.rest_notice is None:
            from maipai_bot_host.presence import rest_notice
            self.rest_notice = rest_notice.RestNotice()
        for at, present in samples:
            self.rest_notice.sample(at, present)
        import shared_look_runner
        from maipai_bot_host.presence import rest_notice
        quiet = bool(self.quiet_values and shared_look_runner.quiet_now(self.quiet_values))
        cue, why = self.rest_notice.decide(now, asleep=asleep, handled=bool(self.handled), faulted=bool(GUARD.faulted), quiet_hours=quiet,
                                           **self.rest_gesture_flags())
        if why in rest_notice.QUIET:
            return
        if why is not None:
            return log(f"rest notice: {cue} held, {why}")
        if REST_NOTICE == "log":
            return log(f"rest notice: {cue} would play (AGENT_REST_NOTICE=log)")
        log(f"rest notice: someone came into view, {cue}")
        self.rest_gesture_play(cue)

    def rest_tick(self, now, asleep):
        if self.resting is None:
            return

        self.rest_notice_tick(now, asleep)
        if asleep or self.home.active:
            return self._end_rest()
        on = body_features.BodyFeatures.stare[0] and not body_features.BodyFeatures.camera_off
        import thermal_shed
        if not on or self.handled or GUARD.faulted or thermal_shed.SHED.idle_still or now - self.resting > STARE_REST_MIN * 60:
            return self._sleep_home("done resting")
        self.start_watcher()
        if now >= self.rest_sway_at:
            self.rest_sway_at = now + REST_SWAY_S
            self._sway()

    def stare_seen(self):
        """Somebody held a look at the resting robot: listen, quietly, with no wake word."""
        if self.resting is None:
            return
        self._end_rest()
        self.cooldown = 0
        self.pending_overheard = self.take_overheard()
        self._wake_home("look")

    def overheard_settings(self, values):
        """robot.overheard.* and the quiet hours, as Home set them. The feature is on until Home says off."""
        if not isinstance(values, dict):
            return
        self._overheard().apply(values)
        quiet = {k: v for k, v in values.items() if isinstance(k, str) and k.startswith("household.quiet_hours.")}
        if quiet:
            self.quiet_values = quiet

    def _soft(self):
        """Commons presence/soft_word: the name spotter seam is this robot's wake listener, the clip source its overheard keeper."""
        if self.soft is None:
            from maipai_bot_host.presence.overheard_wire import OverheardClip
            from maipai_bot_host.presence.soft_word import NameHit, SoftWord

            service = self

            class Listener:
                hit = None

                def feed(self, block):          # the listener subprocess does the hearing; its NAME line sets the hit
                    hit, self.hit = self.hit, None
                    return hit

            class Keeper:
                def take(self):
                    taken = service.take_overheard()
                    if not taken:
                        return None
                    meta, pcm = taken
                    return OverheardClip(int(meta["started_ms_ago"]), int(meta["ended_ms_ago"]), pcm)

            self.soft = SoftWord(Listener(), Keeper(), enabled=False)
            self.soft_hit = NameHit
        return self.soft

    def soft_settings(self, values):
        """robot.wake.soft_word and its sensitivity, as Home set them. Off until Home says on."""
        self._soft().configure(values)

    def name_heard(self, line):
        """A NAME <score> line from the wake listener while the robot sleeps. True when it woke quietly for it."""
        soft = self._soft()
        if self.home is None or self.home.active or self.app_running or self.handled:
            return False
        try:
            score = float(str(line).split()[1])
        except (IndexError, ValueError):
            return False
        soft.spotter.hit = self.soft_hit(score=score)
        wake = soft.on_block(b"")
        if wake is None:
            return False
        words = "words" in str(line)
        if words and (wake.clip is None or len(wake.clip.pcm) < WORDS_MIN_CLIP_S * 32000):
            soft.quiet_until = 0.0                                  # a click must not shut out the real words that follow it
            self.stats().ignored("name", "no speech to send")
            mind_tap.event("think", "decision", "soft wake dropped", reason="no speech to send")      # a click or a cough: nothing for Home to read, so nobody is woken
            return False
        if words:
            self.words_used(time.monotonic())
            log("quiet check: heard speech while asleep, sending the last seconds to MaiPai Home, which decides whether its name was said to the robot")
        else:
            log(f"heard its name ({score:.2f}): waking quietly, Home decides whether it was meant for it")
        self.stats().name_wake()
        with self._quiet_check_lock():
            self.soft_check_open = True
        if wake.clip is not None:
            self.pending_overheard = ({"ok": True, "started_ms_ago": wake.clip.started_ms_ago, "ended_ms_ago": wake.clip.ended_ms_ago}, wake.clip.pcm)
        self.cooldown = time.monotonic() + 15
        self._wake_and_chat("soft word")
        return True

    soft_until = 0.0
    soft_lifted_at = -math.inf

    taking_overheard = False   # True while take_overheard waits for the wake listener to hand over its clip

    def listener_may_stop(self):
        """The idle tick may let the wake listener go. Not while a look, a soft wake or a clip take needs it:
        the listener answers the clip request, and killing it mid-wait lost the clip (6 times in 9 minutes, 2026-12-26)."""
        return (not self.looking and not self.soft_window() and not self.taking_overheard and not self.in_home_conversation()
                and not getattr(self, "name_checking", False))

    def in_home_conversation(self):
        return self.home is not None and bool(self.home.active)

    def wake_in_conversation(self, heard, now):
        """The wake word was heard while a Home conversation is open. True when this took it (acted on or dropped).

        The listener stays on through a conversation, because Home reads the name only from the words and can miss it:
        the owner said "Hey Reachy, turn on the light" twice in an open conversation and Home set both aside
        (2027-01-01). A wake word here starts the conversation again as a wake, which Home answers. The robot's own
        voice never counts, and the 15 s after a wake keeps one "Hey Reachy" from waking it twice."""
        if not self.in_home_conversation():
            return False
        if getattr(self, "voice_state", None) == "speaking" or now < self.cooldown:
            self.stats().ignored("wake word", "conversation")
            return True
        log(f"heard the wake word ({heard}) during a conversation: starting it again as a wake, so Home answers")
        self.stats().wake()
        self.heard_at = time.monotonic()
        self.cooldown = now + 15
        self.last_talk = time.monotonic()
        bearing = BEARINGS.at_wake(self.heard_at)
        self.home.woke_by = WOKE_BY.get("wake word")
        self.home.room, self.heard_room = self.heard_room, None
        self.home.wake(self.heard_at) if bearing is None else self.home.wake(self.heard_at, bearing)
        return True

    def soft_window(self):
        """True while a quiet wake waits for Home's answer or drop: the listener stays on so the wake word is never missed."""
        return time.monotonic() < self.soft_until

    def soft_engaged(self):
        """Home took the soft wake up (answered, asked or noticed): now the head lifts."""
        self.soft_until = 0.0
        with self._quiet_check_lock():
            self.soft_check_open = False
        threading.Thread(target=self._camera_back, daemon=True).start()
        now = time.monotonic()
        if now - getattr(self, "soft_lifted_at", -math.inf) < LIFT_S:
            return
        try:
            enable_wake_motors(lift=True, wanted=lambda: self.app_running and not self.handled and not GUARD.faulted,
                               lifted=lambda: setattr(self, "soft_lifted_at", time.monotonic()))
        except Exception as ex:
            log(f"could not lift the head after the soft wake: {ex}. It still hears and answers.")

    def soft_dropped(self):
        """Home judged the words were not for the robot: close the conversation with no sound and no move."""
        mind_tap.event("think", "decision", "soft wake dropped", reason="Home declined")
        self.soft_until = 0.0
        log("the words were not for the robot: back to sleep, quietly")
        self.home.sleep()
        self.app_running = False
        # Rest again from when it first began, or watch_motion takes the still head for a frozen robot and reopens the conversation.
        self.resting, self.rest_before_soft = self.rest_before_soft, None
        self.cooldown = time.monotonic() + 2
        self._soft().quiet_until = 0.0      # the spotter's own 10 s quiet would ignore the next "Reachy" silently; the 2 s above covers echo

    def take_overheard(self, wait_s=1.5):
        """What the person said just before the look, from the wake listener's memory: (meta, pcm) or None. Never raises."""
        import overheard_keeper
        import shared_look_runner

        try:
            if not self.overheard_on or not (self.listener and self.listener.poll() is None):
                log("overheard: off, or the wake listener is not running: nothing to send")
                return None
            if self.quiet_values and shared_look_runner.quiet_now(self.quiet_values):
                log("overheard: quiet hours: nothing kept")
                return None
            for path in (overheard_keeper.META, overheard_keeper.CLIP):
                if os.path.exists(path):
                    os.remove(path)
            with open(overheard_keeper.REQUEST, "w") as f:
                json.dump({"look_started_s": time.monotonic() - 0.5, "window_s": self.overheard_window, "quiet": False}, f)
            self.taking_overheard = True
            os.kill(self.listener.pid, signal.SIGUSR1)
            end = time.monotonic() + wait_s
            while time.monotonic() < end and not os.path.exists(overheard_keeper.META):
                time.sleep(0.02)
            if not os.path.exists(overheard_keeper.META):
                log(f"overheard: the wake listener did not answer within {wait_s:.1f} s")
                return None
            with open(overheard_keeper.META) as f:
                meta = json.load(f)
            pcm = b""
            if meta.get("ok") and os.path.exists(overheard_keeper.CLIP):
                with open(overheard_keeper.CLIP, "rb") as f:
                    pcm = f.read()
            for path in (overheard_keeper.META, overheard_keeper.CLIP, overheard_keeper.REQUEST):
                if os.path.exists(path):
                    os.remove(path)
            if not meta.get("ok") or not pcm:
                log("overheard: nothing said just before the look")
                return None
            log(f"overheard: {len(pcm) / 32000:.1f} s said {meta['ended_ms_ago'] / 1000:.1f} s before the look goes to Home")
            return meta, pcm
        except Exception as ex:
            log(f"overheard failed, waking without it: {type(ex).__name__}: {ex}")
            return None
        finally:
            self.taking_overheard = False

    def start_watcher(self):
        if self.watcher and self.watcher.poll() is None:
            return
        if time.monotonic() < self.watcher_retry_at:
            return
        # The wake word listener takes the microphone first; the camera comes back after it has it.
        if WAKE_WORD and not (self.listener and self.listener.poll() is None):
            return
        self.watcher_retry_at = time.monotonic() + 30

        here = os.path.dirname(os.path.abspath(__file__))
        python = daemon_link.apps_python()
        try:
            self.watcher = subprocess.Popen(
                [python, "-u", os.path.join(here, "stare_watch.py"), body_features.BodyFeatures.stare[1]],
                stdout=subprocess.PIPE, stderr=None, text=True, start_new_session=True)
        except OSError as ex:
            log(f"look to wake could not start ({type(ex).__name__}); say Hey Reachy instead")
            return
        threading.Thread(target=self._read_watcher, args=(self.watcher,), daemon=True).start()

    def _read_watcher(self, proc):
        for line in proc.stdout:
            if line.startswith("STARE"):
                self.stare_heard = True
            elif line.startswith("FACE") and self.face_samples is not None:
                self.face_samples.append((time.monotonic(), line.split()[-1] == "1"))

    def stop_watcher(self):
        p, self.watcher, self.watcher_retry_at = self.watcher, None, 0.0
        if p and p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGTERM)          # its own group, so the detector stops with it
                p.wait(5)
            except Exception:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except Exception:
                    pass

    def _sleep_home(self, why, settle=0.3):
        """End the Home session and lower the head. settle waits out a head lift that has only just started."""
        log(f"{why}: going to sleep")
        self._end_rest()
        self.reconnect_until = None
        self.last_asleep = True
        self.home.sleep()
        try:
            time.sleep(max(settle, self.swayed_until - time.monotonic()))   # the daemon rejects a move during another
            sleep_sound.go_to_sleep(post, VOLUME, SLEEP_SOUND_VOLUME)     # Pollen's sleep sound is in the daemon: softer through the volume
        except Exception as ex:
            log(f"could not lower the head: {ex}")
            try:
                post(motion_gate.DISABLE)    # not lying down: at least do not hold the motors on (they heat)
            except Exception as ex2:
                log(f"could not switch the motors off either: {ex2}. Restart reachy-mini-daemon.")

    def reconnecting(self):
        return self.reconnect_until is not None

    def clip_path(self, clip_id):
        """One recording of a line (agent/clips, or Home's own recording of it), or None when the robot has none."""
        import clip_rules
        if clip_id.startswith(UNSPOKEN):
            log(f"not saying {clip_id}: the robot never announces its connection")
            return None
        try:
            pack = clip_rules.load_pack(os.path.join(KIT, "clips"))
            picked = clip_rules.pick_line(clip_id, pack, os.path.join(KIT, "home-clips"), self.last_line.get(clip_id))
            path = pack[picked]
        except (OSError, KeyError, ValueError) as ex:
            log(f"cannot say {clip_id}: {ex}. Run install.sh again to restore the clips.")
            return None
        self.last_line = {**self.last_line, clip_id: picked}
        log(f"clip {picked}")
        return path

    def say_clip(self, clip_id):
        """One recorded line, played on the robot with no help from Home."""
        path = self.clip_path(clip_id)
        if path:
            play_async(path)

    def say_clips(self, clip_ids):
        """Several recordings as one sentence, in order (the time is read digit by digit)."""
        paths = [p for p in map(self.clip_path, clip_ids) if p]
        for path in paths:
            play(path)

    def home_status(self, word):
        """The voice client's check-in found Home gone or back. Gone is not announced on its own: nobody asked yet."""
        log(f"Home check-in: {word}")
        self.home_gone = self.check_away = word == "away"
        if self.local is not None:
            self.local.warm() if self.home_gone else self.local.close()
        if word == "back" and self.told_away:
            self.told_away = False
            if not self.last_asleep and not self.posture.quiet():        # head down, it says nothing (owner, 2026-12-20: "I'm back" with its head down)
                self.say_clip("brain.back")

    def reconnected(self):
        if self.reconnecting():
            log("Home is back")
        if self.told_away:
            self.told_away = False
            if not self.asked and not self.last_asleep and not self.posture.quiet():     # never over the person who just woke it, nor asleep
                self.say_clip("brain.back")
        self.asked = False
        self.home_gone = False
        if self.local is not None:
            self.local.close()
        self.reconnect_until = None

    def home_closed(self, why):
        """The session ended by itself. A dropped connection (Home restarting) is retried; anything else
        (not paired, microphone lost) sleeps, so the wake word works again."""
        self.home.active = self.home.trying = False
        self.app_running = False
        self.heard_room = None
        log(f"Home voice stopped: {why}")
        now = time.monotonic()
        unreachable, asked, self.asked = home_pair.unreachable(why), self.asked, False
        self.home_gone = self.home_gone or unreachable
        if unreachable and self.local is not None:
            self.local.warm()                  # loaded now, so the next wake is heard at once
        if unreachable and asked:              # nobody talking, nothing said (owner, 2026-12-30): the antennas show it
            self.say_clip("brain.retry" if self.told_away else "brain.lost")
            self.told_away = True
        if (unreachable and asked) or (not self.reconnecting() and (unreachable or why.startswith(DROPPED))):
            log(f"lost Home: staying up and reconnecting for up to {RECONNECT_S:g} s")
            self.reconnect_until, self.retry_at, self.sway = now + RECONNECT_S, now + RECONNECT_FIRST_S, None
            self.reconnect_since = now
        if not self.reconnecting():
            self._run(self._sleep_home, "the Home conversation ended", 4.0)

    wave_at = 0.0                 # when the antennas wave next while Home is away

    def reconnect_tick(self, asleep):
        now = time.monotonic()
        if not asleep and now < self.reconnect_until and now >= self.wave_at:
            self.wave_at = now + SEARCH_WAVE_EVERY_S
            self._search_wave()
        if asleep and now - self.reconnect_since >= LIFT_S:     # sooner than this the head is still on its way up
            self.reconnect_until = None
        elif asleep:
            return
        elif now >= self.reconnect_until:
            self._run(self._sleep_home, "Home did not come back")
        elif now >= self.retry_at:
            self.retry_at = now + RECONNECT_EVERY_S
            # A retry never takes the microphone: the client connects first and says ANSWERED, and only then
            # home_answered() hands the microphone over. The robot keeps hearing its name through an outage.
            # With local commands and Home known away, the check-in says when Home is back.
            if not self.home.active and not getattr(self.home, "trying", False) and not (self.local is not None and self.check_away):
                self.home.reconnect()
                self.last_talk = now

    def home_answered(self):
        """A retry reached Home: now the wake listener lets the microphone go and the session takes it."""
        self.home.trying = False
        if self.posture.muted:
            return self.home.sleep()
        self.home.active = True
        self.stop_listener()
        self.app_running = True
        self.home.mic()

    def stare_settings(self, values):
        """Look to wake as Home set it. Camera off (robot.vision none) keeps the detector off whatever the switch says."""
        if not isinstance(values, dict):
            return
        stare, level = values.get("robot.wake.stare"), values.get("robot.wake.stare_sensitivity")
        vision = values.get("robot.vision")
        level = level if isinstance(level, str) and level in ("low", "medium", "high") else None
        if not (isinstance(stare, bool) or level or isinstance(vision, str)):
            return

        on, sensitivity = body_features.BodyFeatures.stare
        on = stare if isinstance(stare, bool) else on
        on = on and os.environ.get("AGENT_WAKE_STARE") != "0"      # agent.env 0: never on this robot
        sensitivity = level or sensitivity
        body_features.BodyFeatures.stare = (on, sensitivity)
        if isinstance(vision, str):
            body_features.BodyFeatures.camera_off = vision == "none"
        if self.home is not None:
            self.home.features({"stare": [on, sensitivity], "camera_off": body_features.BodyFeatures.camera_off})

    def home_command(self, kind, payload):
        """A command Home pushed down the channel. An offer, or a notice with its text, wakes a conversation, in which Home says its line.

        A notice that carries only "waiting" (a private one) wakes nothing: the robot never says what it is, and the notice stays in the app.
        Nothing else is used here yet."""
        log(f"Home command: {kind}")
        if kind == "alarm":
            try:
                self.alarm_controller().handle_command(payload if isinstance(payload, dict) else {})
            except ValueError as exc:
                return {"result": f"refused:{exc}"}
            return {"result": "ok"}
        if kind == "announce":
            said = payload.get("text") if isinstance(payload, dict) else None
            if not (isinstance(said, str) and said.strip()):
                return {"result": "refused:empty"}
            if payload.get("urgent") is not True and self.posture.quiet():     # alarms have their own command and never ask
                return {"result": "refused:quiet"}
            return self.announce(said.strip(), payload.get("urgent") is True)
        if kind == "notify_gesture":
            import notify_gesture
            import shared_look_runner
            quiet = bool(self.quiet_values and shared_look_runner.quiet_now(self.quiet_values))
            return notify_gesture.handle(payload, (self.home.body_command if self.home is not None else None), asleep=bool(AGENT_STATE.get("asleep")),
                                         handled=bool(getattr(self, "handled", False)), faulted=bool(GUARD.faulted), quiet=quiet, log=log,
                                         rest=types.SimpleNamespace(flags=self.rest_gesture_flags, play=self.rest_gesture_play))
        if kind == "settings_changed":
            values = payload.get("values") if isinstance(payload, dict) else None
            follow = values.get("robot.follow_reactions") if isinstance(values, dict) else None
            if isinstance(follow, bool):
                media_words.set_enabled(follow)
            hands = values.get("robot.hand_gestures") if isinstance(values, dict) else None
            if isinstance(hands, bool):
                body_features.BodyFeatures.hand_gestures = hands
                if self.home is not None:
                    self.home.features({"hand_gestures": hands})
            if isinstance(values, dict) and any(key.startswith("safety.alarm.") for key in values):
                self.alarm_controller().apply_settings(values)
            self.posture_settings(values)
            self.stare_settings(values)
            self.overheard_settings(values)
            self.soft_settings(values)
            care_mood_settings(values)
            on = values.get("robot.gaze_interest") if isinstance(values, dict) else None
            if isinstance(on, bool):
                body_features.BodyFeatures.gaze_interest = on
                if self.home is not None:
                    self.home.features({"gaze_interest": on})
            import shared_look_runner
            line = shared_look_runner.command(values)
            if line is not None:
                body_features.BodyFeatures.follow_gaze = line
                if self.home is not None:
                    self.home.features({"follow_gaze": line})
            import smile_reflex
            enabled = smile_reflex.wanted(values)
            if enabled is not None:
                body_features.BodyFeatures.smile_reflex = enabled
                if self.home is not None:
                    self.home.features({"smile_reflex": enabled})
            return
        if kind == "notify":
            said = payload.get("text") if isinstance(payload, dict) else None
            if not isinstance(said, str) or not said.strip():
                return
        elif kind != "offer":
            return
        if self.home is None or self.handled:
            log(f"Home {kind}: not waking ({'being handled' if self.home is not None else 'no Home voice client'})")
            return
        if self.home.active:
            log(f"Home {kind}: a conversation is already open")
            return
        self._run_wait(self._offer_wake, kind)

    def _offer_wake(self, kind):
        """The wake for an offer or a notice, in the worker's turn: what was true when it arrived may not be now."""
        if self.handled or self.home.active:
            log(f"Home {kind}: not waking ({'being handled' if self.handled else 'a conversation is already open'})")
            return
        log(f"Home {kind}: waking a conversation")
        self._wake_home("offer")

    def say_aloud(self, text):
        """One line of the body game or of teaching a move, in Home's voice, off the main loop."""
        announce.start(text, False, fetch=lambda words: announce.fetch(self.channel.voice, words),
                       sound=lambda path, seconds: sound_out.play(path, log, seconds),
                       talking=self.someone_talking, log=log)

    def announce(self, text, urgent):
        """Say a line Home sent, in Home's voice for this robot, and answer with what happened. A sleeping body wakes first."""
        said = {}

        def say():
            ok = announce.run(text, urgent, fetch=lambda words: announce.fetch(self.channel.voice, words),
                              sound=lambda path, seconds: sound_out.play(path, log, seconds),
                              talking=self.someone_talking, log=log)
            said["heard"] = bool(ok and self.someone_talking())
            return ok

        with self._channel_alive():
            result = self.speak_awake(say)
        if result == "said":
            self.asked_aloud(text)
        answer = {"result": result}
        if result == "said" and said.get("heard"):
            answer["heard_by_someone"] = True     # only a yes is sent: a body that cannot tell stays silent on it
        return answer

    @contextlib.contextmanager
    def _channel_alive(self):
        """Home's channel thread is busy inside a long command and cannot answer heartbeats: send them from here meanwhile."""
        done = threading.Event()

        def beat():
            while not done.wait(CHANNEL_BEAT_S):
                channel = getattr(self, "channel", None)
                if channel is not None:
                    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    channel.send({"type": "heartbeat", "device_time": now})

        thread = threading.Thread(target=beat, name="channel-beat", daemon=True)
        thread.start()
        try:
            yield
        finally:
            done.set()
            thread.join(1.0)

    def speak_awake(self, say):
        """The one gate in this body's speech path (wake_first.py): awake before any word, and not back to sleep mid-sentence."""
        def wake():
            self.last_talk = time.monotonic()
            self._run_wait(self._wake_and_chat, "announce")
        # Muted: the line is said lying down, so nothing wakes and no microphone opens.
        self.last_talk = time.monotonic()             # the idle clock restarts: no auto-sleep while it is about to speak
        result = wake_first.speak(say, asleep=lambda: AGENT_STATE.get("asleep") is True and not self.posture.muted, wake=wake, tucked=lambda: bool(self.handled or GUARD.faulted), wait_s=WAKE_CONFIRM_S, log=log)
        self.last_talk = time.monotonic()             # and again after the last word, so it returns to its normal sleep rules from here
        return result

    def someone_talking(self):
        return BEARINGS.spoke_within(time.monotonic(), SPEECH_QUIET_S)

    def state_frame(self):
        """What this robot is doing and how it is, for Home (home_report.py)."""
        power = home_report.power_record(read_power(), time.time())
        talking = bool(self.home is not None and self.home.active and not self.last_asleep)
        health = home_report.health_record(power, SYSTEM.read(), list(GUARD.motors), time.time())
        self.last_health = health           # the pulse reads this, so it never measures the system a second time
        return home_report.frame(AGENT_STATE.get("asleep"), self.reconnecting(), talking, self.voice_state, power, health,
                                 daemon_version=self.daemon_version(),
                                 capabilities=home_report.declared_capabilities(bool(EYES_DEVICE and EYES_DEVICE[0].ok), soft_word=SOFT_WORD_ON))

    def daemon_version(self):
        """Pollen's daemon version for the state report, read again every ten minutes; None when the daemon does not answer."""
        now = time.monotonic()
        if now - getattr(self, "_daemon_version_at", 0) > 600:
            self._daemon_version_at = now
            try:
                self._daemon_version = str(get_json("/api/daemon/status").get("version") or "") or None
            except (OSError, ValueError):
                pass                    # keep the last one; the report simply omits it until the daemon answers
        return getattr(self, "_daemon_version", None)

    def battery_tick(self, now):
        """Home away: say a low battery on the robot, once, and never over a person."""
        free = not (self.handled or self.someone_talking() or speaker.DEFAULT.busy()
                    or (self.home is not None and self.home.active) or (self.busy and self.busy.is_alive()))
        line = self.battery.update(now, read_power(), self.home_gone, free)
        if line:
            log(f"MaiPai Home is away: saying {line} myself")
            self.say_clip(line)

    def start_home_report(self):
        self.reporter = home_report.Reporter(home_channel.ChannelSession(), self.state_frame, log=log)
        self.reporter.start()
        try:
            self.start_home_pulse()
        except Exception as exc:        # the pulse is extra: it must never stop the robot from starting
            log(f"the pulse for MaiPai Home did not start ({exc}); the state report still runs. Check agent/home_pulse.py.")

    def start_home_pulse(self):
        """The shared pulse (home_pulse.py): one small record for Home, full on a change and a keepalive otherwise."""
        import home_pulse
        robot_seams = home_pulse.seams(
            power_record=lambda: home_report.power_record(read_power(), time.time()),
            health_record=lambda: getattr(self, "last_health", None),
            handling=lambda: self.handling,
            asleep=lambda: bool(AGENT_STATE.get("asleep")),
            talking=lambda: bool(self.home is not None and self.home.active and not self.last_asleep),
        )
        self.pulse_stop = threading.Event()
        self.pulse = home_pulse.start(home_channel.ChannelSession(), robot_seams, self.pulse_stop, log=log)

    alarm = None                      # the safety alarm (safety_alarm.py), built at Home's first alarm command or setting

    def alarm_controller(self):
        """The shared alarm controller with this robot's speaker, volume and eyes. It plays asleep or awake, through quiet hours."""
        if self.alarm is None:
            def send(frame):
                channel = getattr(self, "channel", None)
                return bool(channel is not None and channel.send(frame))

            sound = safety_alarm.PlayQueue(play, lambda: sound_out.stop(post), log)
            self.alarm = safety_alarm.build(
                home_dir=os.path.join(KIT, "home-clips"), sounds_dir=SOUNDS, play=sound.play, stop=sound.stop, send=send,
                get_volume=lambda: get_json("/api/volume/current", timeout=3).get("volume"),
                set_volume=lambda level: post("/api/volume/set", {"volume": int(level)}, timeout=5),
                present=safety_alarm.presenter(self.head, post, self.alarm_can_move, log))
        return self.alarm

    def alarm_can_move(self):
        """The alarm pose needs motors that are on and a head nobody else is driving."""
        return not self.last_asleep and not (self.home is not None and self.home.active)

    def start_home_channel(self):
        """Open the channel Home sends commands down (offers, setting changes). It reconnects by itself."""
        self.channel = home_channel.HomeChannel(home_channel.ChannelSession(), self.home_command, log=log)
        self.channel.start()
        return self.channel

    def _search_wave(self):
        """While Home is away: the antennas wave once per retry, and end where they were, so no new angle is held."""
        if GUARD.faulted or self.handled:
            return
        running = getattr(self, "waving", None)
        if running is not None and running.is_alive():
            return
        from maipai_bot_host.speech.offline_rules import SEARCH_WAVE
        self.swayed_until = time.monotonic() + sum(step[2] for step in SEARCH_WAVE) + 0.2      # lying down waits for it
        try:
            start = get_json("/api/state/full?with_antenna_positions=true")["antennas_position"]
            right, left = float(start[0]), float(start[1])
        except Exception as ex:
            log(f"could not read the antennas to wave them while reconnecting: {ex}")
            return


        def wave():
            try:
                for d_right, d_left, seconds in SEARCH_WAVE:
                    TOUCH.quiet()              # our own movement, not a hand on an antenna
                    post("/api/move/goto", {"antennas": [right + d_right, left + d_left], "duration": seconds,
                                            "interpolation": "minjerk"})
                    SEARCH_PAUSE(seconds)
            except Exception as ex:
                log(f"could not wave the antennas while reconnecting: {ex}")

        self.waving = threading.Thread(target=wave, daemon=True)
        self.waving.start()

    def _sway(self):
        """A slow look to one side and then the other while waiting: never sitting up frozen."""
        import thermal_shed
        if self.handled or thermal_shed.SHED.idle_still or self.posture.liveliness == "still":
            return
        try:
            if self.sway is None:
                pose = get_json("/api/state/full")["head_pose"]
                self.sway = [pose.get("yaw", 0.0), pose.get("pitch", 0.0), 1]
            yaw, pitch, side = self.sway
            self.sway[2] = -side

            def goto():
                post("/api/move/goto", {"head_pose": {"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": pitch,
                                                      "yaw": yaw + side * 0.08},
                                        "duration": SWAY_S, "interpolation": "minjerk"})
                return yaw + side * 0.08, pitch
            self.head.run("sway", goto)         # like every other head move, asked of the one head owner
            self.swayed_until = time.monotonic() + SWAY_S + 0.2
        except Exception as ex:
            log(f"could not move while reconnecting: {ex}")

    blinks = None                     # idle_rhythm.Blinks when AGENT_IDLE_TIMING is on
    rest_gesture_at = None            # monotonic time of the last gesture played at rest (the shared rule spaces them)
    rest_gesture_thread = None

    def rest_gesture_flags(self):
        """How the agent stands for Home's nod or perk when no body helper is running: the inputs of the shared rest rule."""
        now = time.monotonic()
        return {"resting": self.resting is not None and not (self.home is not None and self.home.active),
                "speaking": speaker.DEFAULT.holder_prio() is not None,
                "waking": bool((self.busy and self.busy.is_alive()) or getattr(self, "looking", False) or self.reconnecting()),
                "since_last_s": None if self.rest_gesture_at is None else now - self.rest_gesture_at}

    def rest_gesture_play(self, cue):
        """A nod (the head dips and returns) or a perk (a small tilt and back), from where the head is now, through the one head owner
        and the daemon's governed motion: the same path as the rest sway."""
        import thermal_shed
        if thermal_shed.SHED.gestures_suspended:
            return
        self.rest_gesture_at = time.monotonic()

        def play():
            try:
                pose = get_json("/api/state/full")["head_pose"]
                yaw, pitch, roll = pose.get("yaw", 0.0), pose.get("pitch", 0.0), pose.get("roll", 0.0)
                dip, tilt = (REST_NOD_RAD, 0.0) if cue == "nod" else (0.0, REST_TILT_RAD)

                def goto(pitch_to, roll_to, seconds):
                    def move():
                        post("/api/move/goto", {"head_pose": {"x": 0, "y": 0, "z": 0, "roll": roll_to, "pitch": pitch_to, "yaw": yaw},
                                                "duration": seconds, "interpolation": "minjerk"})
                        return yaw, pitch_to
                    self.head.run("cue", move)
                goto(pitch + dip, roll + tilt, REST_GESTURE_S)
                time.sleep(REST_GESTURE_S + 0.1)
                goto(pitch, roll, REST_GESTURE_S)
            except Exception as ex:
                log(f"gesture: {cue} at rest failed: {type(ex).__name__}: {ex}")
        self.rest_gesture_thread = threading.Thread(target=play, daemon=True)
        self.rest_gesture_thread.start()

    def _sleep(self):
        if self.home is not None and self.home.active:
            return self._quiet(f"no one talked for {AUTO_SLEEP_MIN:g} min")
        log(f"no one talked for {AUTO_SLEEP_MIN:g} min: going to sleep")
        try:
            post("/api/apps/stop-current-app", timeout=60)
            time.sleep(2)
            sleep_sound.go_to_sleep(post, VOLUME, SLEEP_SOUND_VOLUME)
        except Exception as ex:
            log(f"auto-sleep failed: {ex}")

    def _app_state(self):
        try:
            st = get_json("/api/apps/current-app-status")
            return (st or {}).get("state")
        except Exception:
            return None

    def borrow_mic(self):
        """Pollen's direct-access mode: the daemon lets go of the microphone.

        The camera goes with it, so the daemon's face tracker is stopped first: it reads that camera and spins a whole
        core on the closed feed. The body helper starts it again when it opens."""
        try:
            post("/api/media/tracking/disable")
        except Exception as ex:
            log(f"could not stop the face tracker: {ex}. If the robot runs warm asleep, restart it.")
        try:
            post("/api/media/release")
            time.sleep(1.5)            # the daemon needs a moment to close the device
            self.mic_borrowed = True
            return True
        except Exception as ex:
            log(f"could not borrow the microphone: {ex}")
            return False

    def return_mic(self):
        if not self.mic_borrowed or time.monotonic() < self.return_at:
            return
        if self.home is not None and self.home.active:
            return                    # the Home client reads the sound card itself; the daemon gets it back with the chat app
        try:
            post("/api/media/acquire")
            self.mic_borrowed = False
            log("gave the microphone back to the robot")
        except Exception as ex:
            self.return_at = time.monotonic() + 15
            log(f"could not give the microphone back: {ex}. Retrying in 15 s.")

    chirps = None                  # lively_extras.Chirps when AGENT_CHIRPS=1

    def chirp_wav(self, event):
        """The chirp file for an event, or None: off, quiet hours, a dark room, or too soon after the last one."""
        if self.chirps is None:
            return None
        try:
            import shared_look_runner

            quiet = bool(self.quiet_values and shared_look_runner.quiet_now(self.quiet_values))
            return self.chirps.wav(event, quiet=quiet, night=self.room_dark)
        except Exception as exc:        # a chirp is extra: it never stops a wake or a touch
            log(f"chirps: could not make the {event} sound: {exc}")
            return None

    def chirp(self, event):
        name = self.chirp_wav(event)
        if name:
            play_async(name)

    room_dark = False              # the last camera reading said night (presence/ambient_light)

    def antenna_gesture(self, gesture):
        """A push on an antenna while awake: it counts as a pat."""
        log(f"antenna gesture: {gesture.kind} ({gesture.side})")
        note_pat()
        self.chirp("petted")

    def antenna(self):
        """An antenna touch is waking the robot: hand the microphone back now."""
        self.stop_listener()
        self.return_mic()

    def _antenna_home(self):
        """Home brain option: an antenna touch ends the chat app the daemon auto-starts, then wakes Home."""
        if self._app_state() in ("running", "starting"):
            try:
                post("/api/apps/stop-current-app")
                log("stopped the current app")
            except Exception as ex:
                log(f"could not stop the current app: {ex}. Waking Home anyway.")
        self._wake_home("antenna touch")

    def start_listener(self, borrow=True):
        if self.posture.muted:
            return
        if self.listener and self.listener.poll() is None:
            return
        if time.monotonic() < self.listener_retry_at:
            return
        if self.listener:             # it exited by itself: say why, then wait a short while that grows to 30 s
            self.listener_fails = self.listener_fails + 1 if time.monotonic() - self.listener_began < 60 else 1
            delay = min(30, 3 * 2 ** (self.listener_fails - 1))
            self.listener_retry_at = time.monotonic() + delay
            self.listener = None
            log(f"the wake word listener stopped by itself ({listener_death_reason()}); retrying in {delay} s")
            return
        if borrow and not self.borrow_mic():     # idempotent: safe if already released
            return
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(KIT, "wake.log"), "a") as err:      # the child keeps its own copy of the handle
            self.listener = subprocess.Popen(
                [sys.executable, os.path.join(here, "wake_listener.py"), "--models", os.path.join(KIT, "models"),
                 "--threshold", str(WAKE_THRESHOLD)] + (["--name-head"] if SOFT_WORD_RUNS else [])
                + (["--wake-history", history] if (history := ",".join(f"{k}:{at:.1f}" for k, at in getattr(self, "wake_history", ()))) else []),
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True, cwd=KIT,
                start_new_session=True)   # its own process group, so arecord stops with it
        self.listener_began = time.monotonic()
        if getattr(self, "room_wanted", False):
            self.tell_listener()          # a new listener counts nothing until told
        threading.Thread(target=self._read_listener, args=(self.listener,), daemon=True).start()
        log("listening for the wake word")

    room_wanted = False         # the hub asked for room numbers; memory only, so after a restart nothing is computed until it asks again
    heard_room = None           # the numbers that came with the last wake word; memory only, never logged, dropped with the conversation

    def room_talk(self, wanted):
        """The Home voice client says the hub wants room numbers, or no longer does."""
        self.room_wanted = wanted
        room_file.allow(wanted)
        if not wanted:
            self.heard_room = None
        self.tell_listener(changed=True)

    def show_room(self, block):
        """A new reading, for the robot dashboard's "The room" card (room_file.py, memory only)."""
        room_file.block(block)

    def hearing_help(self, said):
        """The voice client's "on|off <reason>": what Home last said, for the same card, only while the hub asks."""
        if not self.room_wanted:
            return
        on, _, reason = said.partition(" ")
        if on == "off" and reason in room_file.OFF_REASONS:
            self.room_talk(False)                  # the tracker stops and the numbers go at once
            room_file.last_word(False, reason)
        else:
            room_file.hearing(on == "on", reason)

    def tell_listener(self, changed=False):
        """A new listener counts nothing, so it is told only when the hub wants numbers, or when that changed."""
        if not (self.room_wanted or changed):
            return
        proc = getattr(self, "listener", None)
        if proc is None or proc.poll() is not None:
            return
        try:
            proc.stdin.write("room on\n" if self.room_wanted else "room off\n")
            proc.stdin.flush()
        except (AttributeError, OSError, ValueError):
            log("could not tell the wake word listener about room numbers; the next listener is told when it starts")

    def _read_listener(self, proc):
        reading = None          # the ROOM line just before a WAKE
        for line in proc.stdout:
            if line.startswith("ROOM "):
                periodic = line.startswith("ROOM now ")
                try:
                    got = json.loads(line[9 if periodic else 5:])
                    block = {key: got.get(key) for key in ("talk_share", "talk_through_wake", "directions_deg", "background_dbfs")}
                except (ValueError, AttributeError):
                    block = None
                if block is not None and self.room_wanted:
                    self.show_room(block)
                if not periodic:        # only the line of a wake is kept for the hub
                    reading = block
            elif line.startswith("WAKE"):
                self.heard_room, reading = reading if self.room_wanted else None, None
                self.wake_q.put(line.strip())
                if AGENT_OBJ is not None:
                    AGENT_OBJ.record_wake()
            elif line.startswith("NAME"):
                self.name_q.put(line.strip())
            elif line.startswith("NEAR"):
                try:
                    self.stats().near(float(line.split()[1]))
                except (IndexError, ValueError):
                    pass
            elif line.startswith("BURST"):
                try:
                    length = float(line.split()[1])
                    self.stats().burst(length)
                    if SOFT_WORD_MODE == "words" and length >= WORDS_MIN_S:
                        self.name_q.put("NAME 1.00 words")      # the words route: Home reads the clip and decides whether the name was said to the robot
                except (IndexError, ValueError):
                    pass
            elif line.startswith("SHORT"):
                try:
                    self.rest_sound(line, time.monotonic())      # log only; a bad line is ignored and never touches the wake queues
                except Exception:
                    pass
            elif line.startswith("BUSY"):
                self.stats().busy_open()
            elif line.startswith("RING"):
                heard = BEARINGS.samples[-1] if BEARINGS.samples else None      # (when, degrees to face, speech flag)
                log("a phone seems to be ringing" + (f", sound at {heard[1]:.0f} degrees" if heard else ""))

    def note_conversation(self):
        """Write whether a conversation is open, when that changes, so a deploy can wait for it to end (2027-01-02: a deploy
        restarted the agent 12 s after a command). A quiet check is not a conversation until Home takes the words up."""
        open_now = bool(self.home is not None and self.home.active and not self.soft_window())
        if open_now == getattr(self, "_conversation_open", None):
            return
        self._conversation_open = open_now
        try:
            with open(CONVERSATION_STATE + ".new", "w") as f:
                f.write(f"open={int(open_now)} at={int(time.time())}\n")
            os.replace(CONVERSATION_STATE + ".new", CONVERSATION_STATE)
        except OSError as ex:
            log(f"could not write the conversation state: {ex}. A deploy will not wait for this conversation.")

    def take_names(self, now, waiting):
        """Soft wake word lines from the listener (NAME <score>): act on one when the robot waits, and count and log each one it drops.

        A conversation open means the microphone is Home's and Home judges the words, so a name then is rightly not acted on here.
        The cooldown after a wake (15 s) keeps the robot from waking on its own chime or voice; a name heard inside it is logged with
        the time left, so the next measurement can say whether the cooldown costs real names.
        """
        names = getattr(self, "name_q", None)
        while names is not None and not names.empty():
            line = names.get()
            if not waiting or self.app_running:
                self.stats().ignored("name", "conversation")
                mind_tap.event("think", "decision", "sound ignored", reason="conversation active")
            elif now < self.cooldown:
                self.stats().ignored("name", "cooldown")
                mind_tap.event("think", "decision", "sound ignored", reason="wake cooldown")
                log(f"heard its name ({line}) {self.cooldown - now:.0f} s too soon after the last wake: ignored")
            elif now < self.soft_hold_until:
                self.stats().ignored("name", "after a conversation")
                mind_tap.event("think", "decision", "sound ignored", reason="post conversation hold")
            elif SOFT_WORD_MODE == "words" and not self._soft().enabled:
                pass            # Home has not turned the soft wake word on: a burst costs nothing and counts toward nothing
            elif SOFT_WORD_MODE == "words" and not self.words_allowed(now):
                self.stats().ignored("name", "hourly limit")
                mind_tap.event("think", "decision", "sound ignored", reason="hourly limit")
            elif SOFT_WORD_MODE == "shadow":
                try:
                    self.shadow().hit(time.monotonic(), float(str(line).split()[1]))
                except (IndexError, ValueError):
                    pass
            else:
                # From here until the check has opened its window the worker is busy and no window is open yet: the tick
                # took that for "nothing needs the listener" and stopped it at every quiet check (2027-01-01, a TV on).
                self.name_checking = True
                self._run(self._name_check, line)

    name_checking = False

    def _name_check(self, line):
        try:
            return self.name_heard(line)
        finally:
            self.name_checking = False

    soft_hold_until = 0.0
    conversation_was_open = False

    def watch_conversation(self, now, open_now=None):
        """When a conversation closes, hold new quiet checks for SOFT_HOLD_S: the wake listener restarts at once, and the tail of the
        robot's own reply, a television or the room's echo would open the next check with no new person speaking. The wake word is not held."""
        if open_now is None:
            open_now = bool(self.app_running or (self.home is not None and self.home.active))
        with self._quiet_check_lock():
            if self.conversation_was_open and not open_now:
                if not getattr(self, "soft_check_open", False):
                    self.soft_hold_until = now + SOFT_HOLD_S
                self.soft_check_open = False
            self.conversation_was_open = open_now

    words_times = None
    words_capped = False

    def words_allowed(self, now):
        """The words route wakes at most WORDS_PER_HOUR times an hour; the limit is logged once per hour it is hit."""
        if self.words_times is None:
            self.words_times = []
        self.words_times[:] = [t for t in self.words_times if now - t < 3600.0]
        if len(self.words_times) >= WORDS_PER_HOUR:
            if not self.words_capped:
                self.words_capped = True
                log(f"the words route reached its hourly limit ({WORDS_PER_HOUR} quiet wakes): speech is ignored until an hour has passed since the first. Raise AGENT_SOFT_WORDS_PER_HOUR if this was real talk.")
            return False
        self.words_capped = False
        return True

    def words_used(self, now):
        """One quiet wake of the hour is spent (only a wake that really sent a clip to Home)."""
        if self.words_times is None:
            self.words_times = []
        self.words_times.append(now)

    def shadow(self):
        if getattr(self, "shadow_log", None) is None:
            self.shadow_log = wake_stats.Shadow()
        return self.shadow_log

    def shadow_tick(self, now):
        """Write the lines of the names the head would have woken on whose window has closed (shadow mode only)."""
        if SOFT_WORD_MODE == "shadow":
            for line in self.shadow().due(now):
                log(line)

    rest_sound_at = None

    def rest_sound(self, line, now):
        """A SHORT <seconds> <peak> line from the wake listener: a clap or a door. Log only (AGENT_REST_SOUND_LOG=1), outside a session and
        awake, one line per 5 s. Nothing moves: whether to startle comes after the owner has read a day of these lines."""
        if SURROUNDINGS is not None and not (self.home is not None and self.home.active) and not speaker.DEFAULT.busy():   # not its own sound
            SURROUNDINGS.loud(now)
        if not REST_SOUND_LOG or AGENT_STATE.get("asleep") or (self.home is not None and self.home.active):
            return
        try:
            _, seconds, peak = line.split()
            seconds, peak = float(seconds), float(peak)
        except ValueError:
            return
        if not (math.isfinite(seconds) and math.isfinite(peak)) or (self.rest_sound_at is not None and now - self.rest_sound_at < 5.0):
            return
        self.rest_sound_at = now
        log(f"rest sound: short burst {seconds:.2f} s, peak {peak:.0f}, would startle (log only, nothing moved)")

    def stats(self):
        if self.wstats is None:
            self.wstats = wake_stats.WakeStats(time.monotonic())
        return self.wstats

    def stats_tick(self, now, should_hear):
        """Feed the hourly wake counters: should the robot be listening now, and does the listener hold the microphone."""
        st = self.stats()
        st.tick(now, should_hear, bool(self.listener and self.listener.poll() is None))
        line = st.report(now)
        if line:
            log(line)

    def stop_listener(self):
        p, self.listener = self.listener, None
        if p and p.poll() is None:
            # Stop the listener and its arecord together, or the microphone
            # stays busy and the robot cannot take it back.
            try:
                os.killpg(p.pid, signal.SIGTERM)
                p.wait(5)
            except Exception:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except Exception:
                    pass
            log("stopped listening for the wake word")

    @property
    def handled(self):
        """True while the motors are off because the robot is held or lying down."""
        return bool(self.handling and self.handling.handled)

    def watch_motion(self, now, state, asleep):
        """Never leave the robot sitting up and frozen, whatever the cause: restart the conversation, then lie down."""
        if self.home is None or self.stillness is None:
            return
        proc = getattr(self.home, "proc", None)
        if self.home.active and proc is not None and proc.poll() is None:
            self.stillness = Stillness()
            return
        busy = self.busy and self.busy.is_alive()
        import thermal_shed                  # when very hot the idle holds still on purpose (H1); auto-sleep lays it down
        if thermal_shed.SHED.idle_still or self.handled or asleep or busy or self.resting is not None or self.reconnecting() or state.get("control_mode") == "disabled" or now < self.cooldown:
            self.stillness = Stillness()      # lying down, being handled or just woken is not frozen
            return
        still = self.stillness.update(now, state)
        if still < STILL_S:
            if still == 0.0:
                self.moves += 1
                if self.moves > 5:            # it is really moving again
                    self.stuck = 0
            return
        self.stillness, self.moves = Stillness(), 0
        self.stuck += 1
        self.cooldown = now + 15
        if self.stuck > 2:
            self.stuck = 0
            self._run(self._sleep_home, "awake but still not moving after two restarts")
        else:
            self._run(self._revive)

    def _revive(self):
        quiet = not getattr(self, "resumed", True) and time.monotonic() - getattr(self, "started", 0.0) < RESUME_WINDOW_S
        self.resumed = True
        log(f"awake but not moving for {STILL_S:g} s: " + ("resuming the conversation after a restart, quietly" if quiet else "restarting the conversation"))
        if self.home.active:
            self.home.sleep()
            time.sleep(2)
        self._wake_home("resume" if quiet else "revive")

    last_asleep = False               # what the last tick saw: a sleeping robot says nothing when Home returns
    power_state = None                # plugged, battery or low, as last logged
    power_check_at = 0.0
    voice_state = None                # listening, thinking or speaking, as the Home voice client last said
    battery = None                    # offline_alerts.Battery, made at the first check

    def tick(self, now, asleep, daemon_ok, media_on):
        self.last_asleep = bool(asleep)
        self.note_conversation()
        if now >= self.power_check_at:
            self.power_check_at = now + POWER_CHECK_S
            self.power_state, line = power_change(self.power_state)
            if line:
                log(line)
            if self.home is not None:
                self.battery = self.battery or offline_alerts.Battery()
                self.battery_tick(time.monotonic())
        if self.alarm is not None:
            self.alarm.tick()             # replays a live alarm when Home's repeat did not come
        if self.local is not None and self.local.timer_due():
            threading.Thread(target=self.say_clips, args=(["cmd.timer_done"],), daemon=True).start()
        if self.posture.muted:
            return self.mute_tick(time.monotonic(), asleep, daemon_ok)
        if not daemon_ok or asleep is None:
            return
        if now >= self.next_app_poll:
            self.next_app_poll = now + 5
            running = self.talking()
            if running and not self.app_running:
                self.last_talk = time.monotonic()
            self.app_running = running
        # Boot: wake and start chatting once, shortly after power-on.
        if self.booted:
            self.booted = False
            if asleep and not self.app_running:
                self._run(self._wake_and_chat, "boot")
                return
        # Wake word: only while asleep, with no app holding the robot.
        busy = self.busy and self.busy.is_alive()
        if self.resting is not None and not busy:
            if self.stare_heard:
                self.stare_heard = False
                self._run(self.stare_seen)
                return
            self.rest_tick(time.monotonic(), asleep)
            busy = self.busy and self.busy.is_alive()
        if self.home is not None and self.home.active and asleep and not self.handled and not busy and now >= self.cooldown:
            # Something else put the robot to sleep (the dashboard, the API): end the session, or the wake word never listens again.
            log("the robot is asleep: ending the Home conversation")
            self.home.sleep()
            self.app_running = False
        # The Trigger keeps its own monotonic clock: the robot's wall clock can jump when the network sets it.
        self.survey = self.survey or survey.Trigger()   # a Companion built without __init__ still gets one
        self.survey.note_held(time.monotonic(), handling_watch.held())
        if self.survey_tick(time.monotonic(), asleep):
            return
        if self.home is not None and self.reconnecting() and not busy:
            self.reconnect_tick(asleep)
        # Listen while asleep, and in Home mode also while sitting up with no conversation open (after a restart)
        # and while a dropped connection is retried: the head is up all that time.
        waiting = asleep or (self.home is not None and not self.home.active)
        self.shadow_tick(time.monotonic())
        self.stats_tick(time.monotonic(), bool(WAKE_WORD and waiting and not self.app_running and not (self.busy and self.busy.is_alive())))
        if WAKE_WORD and waiting and not self.app_running and not busy and now >= self.cooldown:
            self.start_listener()
        elif WAKE_WORD and self.in_home_conversation() and not asleep and not busy and now >= self.cooldown:
            self.start_listener()         # through a conversation too: the client reads the shared sound card beside it
        elif WAKE_WORD and waiting and not self.app_running and not busy:
            pass                          # only the 15 s after a wake are in the way: they hold a start back, they stop nothing
        elif self.listener_may_stop():
            if self.listener:
                self.stop_listener()
            if not busy:
                self.return_mic()
        self.watch_conversation(now)
        if not self.looking:
            self.take_names(now, waiting)
            while not self.wake_q.empty():
                heard = self.wake_q.get()
                if self.soft_window() and self.home is not None and self.home.active:
                    log(f"heard the wake word ({heard}) during a quiet wake: it is a real wake")
                    self.stats().wake()
                    self.heard_at = time.monotonic()
                    self.cooldown = now + 15
                    self.soft_until = 0.0
                    self.home.confirmed(BEARINGS.at_wake(self.heard_at))   # the signs now, and Home is told where the word was said
                    self._run(self.soft_engaged)       # the head lifts; Home already has the microphone and hears her name
                    continue
                if self.wake_in_conversation(heard, now):
                    continue
                if waiting and not self.app_running and self.busy and self.busy.is_alive():
                    self.wake_q.put(heard)           # kept for when the worker is free, and counted once, then
                    break
                if not (waiting and not self.app_running):
                    self.stats().ignored("wake word", "conversation")        # counted, never silent
                    mind_tap.event("think", "decision", "sound ignored", reason="conversation active")
                if waiting and not self.app_running:
                    log(f"heard the wake word ({heard})")
                    self.stats().wake()
                    self.shadow().real_wake(time.monotonic())
                    self.heard_at = time.monotonic()
                    self.cooldown = now + 15
                    self._run(self._wake_and_chat, "wake word")
        # Auto-sleep: chat app running, awake, and no one has spoken for a while.
        sleep_min = quiet_sleep_minutes()
        if (sleep_min > 0 and self.app_running and not asleep
                and time.monotonic() - self.last_talk > sleep_min * 60):
            self.last_talk = time.monotonic()
            if SURVEY and self.home is not None and self.handling is not None and not self.handled and not GUARD.faulted \
                    and self.survey.idle_due(time.monotonic()):
                self._run(self._survey, "idle", False)
            else:
                self._run(self._sleep)


def listener_death_reason():
    """The last real error line the wake listener wrote to wake.log, so a dead listener says why in agent.log (not only that it died)."""
    try:
        with open(os.path.join(KIT, "wake.log"), "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 4000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return "no reason in wake.log"
    for line in reversed(lines):
        if line.strip() and "near miss" not in line and "pcm_read" not in line and not line.startswith(("  ", "Traceback")):
            return line.strip()[:160]
    return "no reason in wake.log"


def uptime():
    try:
        with open("/proc/uptime") as f:
            return float(f.read().split()[0])
    except Exception:
        return 1e9


# Lines of the daemon journal the kit reacts to: (pattern, event kind).
JOURNAL_PATTERNS = POLLEN["journal_patterns"]


def motors_off(ids):
    """Torque off the named motors (the antennas), or every motor when ids is None."""
    try:
        if ids is None:
            post("/api/motors/set_mode/disabled", timeout=10)
        else:
            code = ("from reachy_mini import ReachyMini\n"
                    "with ReachyMini(connection_mode='localhost_only', media_backend='no_media', log_level='ERROR') as r:\n"
                    f"    r.disable_motors(ids={ids!r})\n")
            subprocess.Popen([daemon_link.apps_python(), "-c", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        log(f"motor fault: stopped moving {', '.join(ids) if ids else 'every motor'}")
    except Exception as ex:
        log(f"motor fault: could not turn the motor off: {ex}. Turn the robot off.")


def ask_for_help(motors):
    """Say that a motor is stuck: a falling three-note call, repeated while it stays that way."""
    log(f"HELP: {', '.join(motors)} is stuck. Turn the robot off, check that nothing is catching it, and turn it on again.")
    play_async("help.wav")


GUARD = MotorGuard(motors_off, ask_for_help)


def stop_stock_app():
    """Pollen's chat app runs beside Home only by mistake: end it."""
    try:
        post("/api/apps/stop-current-app", timeout=20)
        log("stopped Pollen's chat app: in Home mode Home answers")
    except Exception as ex:
        log(f"could not stop Pollen's chat app: {ex}")


def _stock_state():
    try:
        return (get_json("/api/apps/current-app-status") or {}).get("state")
    except Exception:
        return None


def _stock_help():
    log("HELP: Pollen's chat app keeps starting beside Home. Turn the robot off and on again; if it repeats, run ~/maipai-agent/brain-mode.sh home.")
    play_async("help.wav")


STOCK_GUARD = StockAppGuard(_stock_state, stop_stock_app, _stock_help)


RELOCK_S = 60.0           # the startup app is cleared again this often, in case a daemon update or the app store sets it back
TOUCH_POLL_S = 0.25       # how often the antennas are read while the robot sleeps
MAIN_POLL_S = 1.0         # how often the main loop reads the daemon state
POLL_GAP_S = 0.25         # the two loops share one budget: together they read the daemon at most four times a second
TOUCH_STATE_PATH = "/api/state/full?with_antenna_positions=true&with_control_mode=true"
_poll_at = {"main": 0.0, "touch": 0.0, "any": 0.0}
_touch_state = {"at": 0.0, "state": None}   # the newest daemon read by the antenna loop, for the main loop to reuse while asleep


def poll_due(loop, gap, now=None):
    """True when this loop may read the daemon state: at least `gap` since this loop last read it, and at least
    POLL_GAP_S since any loop did. Across both loops that is at most four reads a second."""
    now = time.monotonic() if now is None else now
    if now - _poll_at[loop] < gap - 1e-6 or now - _poll_at["any"] < POLL_GAP_S - 1e-6:
        return False
    _poll_at[loop] = _poll_at["any"] = now
    return True


def heat_fault():
    """H9: the red fault eyes at 85 C or while the firmware is throttling for heat, or None when nothing is wrong."""
    import thermal_shed
    return ERROR if thermal_shed.SHED.fault else None


def heat_line(comp, asleep):
    """H9: the warm-up line, once per warm spell. Awake only: the robot never speaks asleep, and never over another line."""
    import thermal_shed
    if not asleep and not carry_line_must_wait(comp):
        thermal_shed.SHED.warm_line(comp.say_clip)


def touch_watch(comp):
    """Home mode: wake from an antenna touch without the daemon's own touch watcher, which is switched off with its startup app."""
    next_lock = 0.0
    gestures = None
    if setting("AGENT_ANTENNA_GESTURES", 0):
        try:
            import lively_extras
            gestures = lively_extras.Gestures()
        except Exception as ex:
            log(f"antenna gestures are off: {ex}")
    while True:
        now = time.monotonic()
        if now >= next_lock:
            next_lock = now + RELOCK_S
            lock_out_stock_startup()
        if not AGENT_STATE.get("asleep"):
            TOUCH.update(None, False)
            if gestures is None:
                time.sleep(1.0)
                continue
            try:
                if GUARD.faulted or comp.handled:     # a stuck antenna, or a robot in the hand, is not a pat
                    gestures.reset()
                else:
                    seen = gestures.update(get_json(lively_extras.GESTURE_PATH, timeout=1) or {}, time.monotonic())
                    if seen:
                        comp.antenna_gesture(seen)
            except Exception:
                gestures.reset()
            time.sleep(lively_extras.GESTURE_POLL_S)
            continue
        if gestures is not None:
            gestures.reset()
        if not poll_due("touch", TOUCH_POLL_S):
            time.sleep(0.02)          # the main loop just read: wait for the shared budget instead of skipping a reading
            continue
        try:
            full = get_json(TOUCH_STATE_PATH, timeout=1) or {}
        except Exception:
            full = {}
        _touch_state["at"] = time.monotonic()
        _touch_state["state"] = full or None
        present = full.get("antennas_position")
        if TOUCH.update(present, True) and not GUARD.faulted:
            log("antenna touch: waking up (read by the kit, the daemon's chat app start is off)")
            READY.note("antenna")
            note_pat()
            comp.chirp("petted")
            comp.cue_begin()
            comp.antenna_at = time.monotonic()
            comp._run(comp._antenna_home)
        time.sleep(TOUCH_POLL_S)


def head_pat_step(comp, pats, path):
    """One head pose reading while awake. Speech wobble, face tracking and a conversation all move the head, so they hold the rule."""
    if AGENT_STATE.get("asleep"):
        pats.forget()
        return None
    held = bool(GUARD.faulted or comp.handled or (comp.home is not None and comp.home.active) or speaker.DEFAULT.holder_prio() is not None)
    verdict = pats.update(get_json(path, timeout=1) or {}, held)
    if verdict is None:
        return None
    log(f"head pat: {verdict}")
    if verdict != "enough":
        note_pat()
    if verdict == "content":
        comp.chirp("petted")
    return verdict


def head_pat_watch(comp):
    """AGENT_HEAD_PAT=1: a stroke on the head counts as care, like an antenna push."""
    try:
        import head_pats
        pats = head_pats.HeadPats()
    except Exception as ex:      # an older shared package has no rule: the robot runs without head pats
        return log(f"head pats are off: {ex}. Run install.sh again to update the shared package.")
    failing = False
    while True:
        try:
            head_pat_step(comp, pats, head_pats.PATH)
            failing = False
        except Exception as ex:      # a pat is extra and never stops the robot
            if not failing:
                log(f"head pats: could not read the head: {type(ex).__name__}: {ex}")
            failing = True
            time.sleep(5)
        time.sleep(head_pats.POLL_S)


class ReadyGate:
    """Says once per app start that the robot can hear you.

    The app prints "Audio pipeline latency" from a 5 second timer it sets when the audio pipeline
    starts, so that line is 3 to 4 s later than the moment the robot can answer. The real moment is
    the chat session coming up after the audio pipeline started. The latency line stays as the
    signal for a brain that prints no session line.
    """

    REARM_S = 30.0    # a ready signal this long after the last one is a new wake whose start line was missed

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.reset()
        self.done_at = None

    def reset(self):
        self.pipeline = False
        self.session = False
        self.done_at = None

    def note(self, kind):
        """Feed one journal event kind; True when this event is the moment to say ready."""
        if kind in ("appstart", "appstop", "antenna"):
            self.reset()
            return False
        if kind not in ("pipeline", "session", "ready"):
            return False
        if self.done_at is not None:
            if kind != "ready" or self.clock() - self.done_at < self.REARM_S:
                return False
            self.reset()
        if kind == "pipeline":
            self.pipeline = True
        elif kind == "session":
            self.session = True
        if kind == "ready" or (self.pipeline and self.session):
            self.done_at = self.clock()
            return True
        return False


READY = ReadyGate()


# Every journal line that shows the conversation is alive restarts the quiet clock for auto-sleep.
TALK_KINDS = {"emotion", "dance", "tool", "camera", "volume", "tracking", "user", "assistant", "audio", "barge"}


def parse_journal_line(line):
    """Return (kind, groups) for the first pattern that matches, else None."""
    for rx, kind in JOURNAL_PATTERNS:
        m = rx.search(line)
        if m:
            return kind, m.groups()
    return None


def journal_reader(q):
    """Follow the daemon journal and push recognized events."""
    while True:
        p = None
        try:
            p = subprocess.Popen(["journalctl", "-u", "reachy-mini-daemon", "-f", "-n", "0", "-o", "cat"],
                                 stdout=subprocess.PIPE, text=True, errors="ignore")
            for line in p.stdout:
                hit = parse_journal_line(line)
                if hit:
                    q.put(hit)
        except Exception as ex:
            log(f"journal reader error: {ex}")
        finally:
            if p is not None:
                reap(p)                 # or every restart of journalctl leaves a zombie and an open pipe
        time.sleep(5)


def reap(p):
    """End a child we stopped reading and collect it."""
    try:
        if p.poll() is None:
            p.kill()
        p.wait(5)
        p.stdout.close()
    except Exception as ex:
        log(f"could not end a finished child process: {ex}")


# The sensor read is camera_light.py; the rule (exposure to eye brightness) is commons presence/ambient_light.
find_sensor, room_level = camera_light.find_sensor, camera_light.room_level


# ---------- main ----------
SUPPORTED_APP = POLLEN["app_version"]


def app_version():
    """The installed conversation app version, read from its dist-info folder name, or None."""
    import glob
    for d in glob.glob(daemon_link.APPS_VENV + "/lib/python3.*/site-packages/reachy_mini_conversation_app-*.dist-info"):
        return os.path.basename(d)[len("reachy_mini_conversation_app-"):-len(".dist-info")]
    return None


def check_app_version():
    """Say clearly, once at start, when the installed conversation app is not the one data/pollen.json describes."""
    seen = app_version()
    if seen != SUPPORTED_APP:
        log(f"ERROR: the conversation app is {seen or 'not installed'}, but this kit was proved with {SUPPORTED_APP}. Wake behavior "
            f"and move timing may be wrong. Install {SUPPORTED_APP}, or update data/pollen.json after proving the new version on a robot.")


LISTEN_EYES_S = 32.0          # a little past the longest listening pose (30 s in home_body.py): the client's POSE off ends cyan sooner
SPEAK_TAIL_S = 20.0           # Home says `listening` when the reply is sent; the robot may still be saying it this long


def home_state(comp, eyes, state, now, convo=None):
    """Home's listening, thinking or speaking: note it, blink once when the robot stops talking, and return the eyes' talk state.
    `listening` never turns the eyes cyan here: cyan comes with the pose, from the client's POSE line (listening_sign)."""
    if comp.voice_state == "speaking" and state != "speaking" and getattr(comp, "blinks", None) is None:
        eyes.raw("BLINK")
    comp.voice_state = state
    if state == "speaking":
        comp.activity()
    if state == "listening":          # still saying the reply: keep the speaking look until the pose says it listens
        return ("speak", min(convo[1], now + SPEAK_TAIL_S)) if convo and convo[0] == "speak" else None
    return {"thinking": ("think", now + 20), "speaking": ("speak", now + 60)}.get(state)


SLEEP_WORDS_S = 30.0     # words heard longer ago than this did not cause the sleep Home asks for now


def sleep_why(rest, heard, now):
    """The log line for a sleep Home's client reports. When Home asked for it, the line carries the words Home heard, so a
    misheard line can be told from a real "go to sleep" (owner, 2027-01-01: Home slept the robot 9 s after a wake and no log
    on the robot held the words). `heard` is (words, when) for the last line Home sent, or None."""
    if rest == "quiet":
        return f"no one talked for {AUTO_SLEEP_MIN:g} min"
    if heard and now - heard[1] <= SLEEP_WORDS_S:
        return f'Home requested sleep (Home heard: "{heard[0][:120]}")'
    return "Home requested sleep (Home sent no words for it)"


def listening_sign(comp, rest, now, listening):
    """The client's POSE line: the robot starts or stops showing that it listens. On: the eyes go cyan at the moment the antennas
    and head take the pose. Off: they leave cyan with it. Listening makes no sound. Returns the listening flag: the time
    by which an end must have come, or None when the pose is down. This is the only place the flag changes."""
    on, _, why = rest.partition(" ")
    if on != "on":
        if listening is not None:
            log(f"listening signs off ({why})")
        return None
    log(f"listening signs on ({why}): pose, cyan eyes")
    return now + LISTEN_EYES_S


def sleeping(pitch, z, control_mode, was):
    """The sleep pose (head tipped forward about 24 degrees and lowered 4 cm), or motors still off since it: a limp head
    relaxes out of the pose within seconds, which read as a wake (robot log, 2027-01-02 06:27:41). `was` is None at a
    start, where motors off means asleep. A robot that was awake stays awake when its motors go off."""
    return (pitch > 0.3 and z < -0.03) or (control_mode == "disabled" and was is not False)


def eyes_resting(asleep, control_mode, listening, convo, handled):
    """True when the eyes belong off. The sleep pose says so, and so do motors that are off with nothing going on: a limp
    head often settles outside the sleep pose, and after a restart the eyes then lit on a sleeping robot (owner,
    2027-01-02). A conversation keeps them lit, and so does a hand holding the robot (the motors go off then too)."""
    return bool(asleep) or (control_mode == "disabled" and listening is None and not convo and not handled)


def look_kind(asleep, sleepy, listening, overlay, connecting, convo, offline=False):
    """Which look the eyes show. `listening` is the one listening flag: it is set only by the pose's own on and off
    (listening_sign), and while it is set an awake robot's eyes are cyan over everything else. Nothing else makes cyan, so
    the eye color cannot part from the head and antennas (owner, 2027-01-01: pose up, eyes white)."""
    if asleep:
        return "asleep"
    if sleepy:
        return "getting sleepy"
    if listening is not None:
        return "listen"
    if offline:
        return "offline"           # Home cannot be reached: the eyes show it, with no words (owner, 2027-01-01)
    if overlay:
        return "overlay"
    if connecting:
        return "connecting"
    return convo[0] if convo else "idle"


def start_extras(comp):
    """The opt-in chirps and surroundings mood (lively_extras.py). Both are off unless agent.env turns them on."""
    global SURROUNDINGS
    if setting("AGENT_CHIRPS", 0):
        try:
            import lively_extras
            comp.chirps = lively_extras.Chirps(SOUNDS, _write_wav)
        except Exception as ex:
            log(f"chirps are off: {ex}")
    if setting("AGENT_SURROUNDINGS_MOOD", 0):
        try:
            import lively_extras
            SURROUNDINGS = lively_extras.Surroundings(os.path.join(KIT, "surroundings-mood.json"))
        except Exception as ex:
            log(f"the surroundings mood is off: {ex}")


def surroundings_tick(comp, now, room_ev):
    """The 10 second report: how dark the room is (None when the camera is off) and whether the battery is low."""
    from maipai_bot_host.companion_state.mood import DARK_EV

    comp.room_dark = room_ev is not None and room_ev >= DARK_EV
    if SURROUNDINGS is not None:
        try:
            SURROUNDINGS.tick(now, room_ev, comp.power_state == "low")
        except Exception as exc:
            log(f"surroundings mood: could not keep it: {exc}")


def main():
    room_file.start()                 # a room value left by a crash must not show
    if setting("AGENT_BRAIN_MODE", "agent") == "stock":
        log("Stock is selected; agent behavior is disabled")
        return
    log("service start")
    try:
        result = subprocess.run([os.path.join(KIT, "mic-firmware.sh"), "apply"],
                                capture_output=True, text=True, timeout=30)
        if result.returncode:
            log(f"microphone setup failed (exit {result.returncode}): {result.stderr.strip() or result.stdout.strip()}")
        else:
            log(f"microphone setup applied: {result.stdout.strip()}")
    except Exception as ex:
        log(f"microphone setup failed: {ex}")
    try:
        result = subprocess.run([os.path.join(KIT, "camera-color.sh"), "apply"],
                                capture_output=True, text=True, timeout=30)
        if result.returncode:
            log(f"camera color setup failed (exit {result.returncode}): {result.stderr.strip() or result.stdout.strip()}")
        else:
            log(f"camera color setup applied: {result.stdout.strip()}")
    except Exception as ex:
        log(f"camera color setup failed: {ex}")
    try:
        result = subprocess.run([os.path.join(KIT, "move-clock.sh"), "apply"], capture_output=True, text=True, timeout=30)
        log(f"move clock setup: {(result.stderr if result.returncode else result.stdout).strip()}")
    except Exception as ex:
        log(f"move clock setup failed: {ex}")
    check_app_version()
    if SOFT_WAKE:
        make_sounds()
    restore_wake_sound()   # Pollen's own wake tone stays; an earlier kit had silenced it
    set_volume_later(5)
    os.makedirs(KIT, exist_ok=True)
    # A listener left over from an earlier run would keep the microphone busy.
    subprocess.run(["pkill", "-f", "maipai-agent/wake_listener.py"], check=False)
    subprocess.run(["pkill", "-f", "maipai-agent/stare_watch.py"], check=False)
    eyes = Eyes()
    EYES_DEVICE[:] = [eyes]
    comp = Companion()
    start_extras(comp)

    def live_handling_line(event):
        """Home's own recording for this moment of being handled, when the voice client is up; None when it is not."""
        home = comp.home
        if home is None or home.proc is None or home.proc.poll() is not None:
            return None
        return home.live_line(event)

    comp.handling = handling_watch.start(get_json, post, play_async, log, os.path.join(KIT, "clips"), busy=lambda: carry_line_must_wait(comp), loud=speaker.DEFAULT.busy,
                                        home_dir=os.path.join(KIT, "home-clips"), live=live_handling_line,
                                        speaking=lambda: speaker.DEFAULT.holder_prio() is not None, on_state=state_hook(),
                                        sleeping=lambda: bool(AGENT_STATE.get("asleep")))
    preload_lines(os.path.join(KIT, "clips", clip) for clip in handling_watch.CLIPS["carry"] + handling_watch.CLIPS["help"])
    clips = None
    if CLIPS:
        try:
            clips = ClipMonitor()
        except Exception as ex:   # a missing pack or module never stops the eyes and the sleep logic
            log(f"canned clips are off: {ex}")
    if AGENT:
        try:
            import clip_rules
            start_agent(eyes, clip_rules.load_pack(os.path.join(KIT, "clips") if os.path.isdir(os.path.join(KIT, "clips")) else None))
        except Exception as ex:   # the agent never stops the eyes and the sleep logic
            log(f"body agent is off: {ex}")
    if AGENT_DISCOVERY:
        start_discovery()
    q = queue.Queue()
    threading.Thread(target=journal_reader, args=(q,), daemon=True).start()
    if BRAIN_MODE == "home":
        comp.home = HomeVoice(q)
        comp.home.start()
        comp.start_home_channel()
        comp.start_home_report()
        threading.Thread(target=touch_watch, args=(comp,), name="touch-watch", daemon=True).start()
        if setting("AGENT_HEAD_PAT", 0):
            threading.Thread(target=head_pat_watch, args=(comp,), name="head-pat", daemon=True).start()
        if setting("AGENT_LOCAL_COMMANDS", 0):
            try:
                import local_commands
                comp.local = local_commands.LocalCommands(get_volume=lambda: VOLUME, set_volume=lambda v: set_owner_volume(str(v)),
                                                          timezone=setting("AGENT_TIMEZONE", ""))
                log("local commands are on: time, timer, volume and stop work without MaiPai Home")
            except Exception as ex:      # a missing package or model never stops the robot
                log(f"local commands are off: {ex}. Run install.sh again to add what they need.")
    import link_watchdog
    link_watchdog.start(log)   # checks the gateway and the brain computer; see link_watchdog.py
    sensor = find_sensor()
    log(f"camera sensor: {sensor}")

    room = 0.6 / 0.87   # assume a normal room until measured
    room_target = room
    next_room = 0.0
    asleep = None
    last_heard = None      # (words, when) of the last line Home heard, for the sleep log line
    state = None
    sleepy_until = 0.0
    daemon_ok = True
    next_poll = 0.0
    backend_guard = BackendGuard(lambda: get_json("/api/daemon/status"), lambda: _post_raw("/api/daemon/restart", timeout=10), log)
    media_on = False

    overlay = None          # dict(look, until, ops, t0, fam)
    waking = None           # wake_blink.Waking: blinking until the camera sees
    convo = None            # ("listen"|"think"|"speak", until)
    listening = None        # the one listening flag: set only by the pose's own on and off (listening_sign)
    next_blink = time.monotonic() + random.uniform(1, 12)
    if setting("AGENT_IDLE_TIMING", 0):
        import idle_rhythm
        comp.blinks = idle_rhythm.Blinks(time.monotonic())
    party_step = 0.0
    ramp = None             # (start_i, end_i, t0, dur, look)

    while True:
        now = time.monotonic()
        AGENT_STATE["asleep"] = asleep
        while AGENT_OBJ is not None and not AGENT_LOOKS.empty():   # a look the brain computer asked for through the body agent
            fam = AGENT_LOOKS.get()
            look = next(lk for f, lk, _n in FAMILIES if f == fam)
            overlay = dict(look=look, until=now + 3.0, ops=script(fam, 3.0), t0=now, fam=fam)

        # --- poll the daemon once a second; asleep, the antenna loop's read is reused instead of a second request ---
        if now >= next_poll:
            next_poll = now + MAIN_POLL_S
            st, tried = None, False
            if AGENT_STATE.get("asleep") and now - _touch_state["at"] < MAIN_POLL_S:
                st, tried = _touch_state["state"], True     # a failed read still counts: the daemon not answering is logged asleep too
            elif poll_due("main", MAIN_POLL_S, now=now):
                tried = True
                try:
                    st = get_json(TOUCH_STATE_PATH)
                except Exception:
                    st = None
            if st is not None:
                state = st
                hp = st.get("head_pose") or {}
                pitch, z = hp.get("pitch", 0.0), hp.get("z", 0.0)
                now_asleep = sleeping(pitch, z, st.get("control_mode"), asleep)
                if not daemon_ok:
                    log("daemon reachable again")
                daemon_ok = True
                backend_guard.well()
                if asleep is not None and now_asleep != asleep:
                    log(f"{'ASLEEP' if now_asleep else 'AWAKE'} (pitch {pitch:.2f}, z {z:.3f})")
                    if not now_asleep:
                        set_volume_later()   # any wake, however it started: the app resets it to 62
                        # Waking: fade up from off, and blink until the camera sees clearly.
                        eyes.apply(dict(IDLE, i=0.0), room)
                        ramp = (0.0, IDLE["i"], now, 2.0, IDLE)
                        overlay = dict(look=IDLE, until=now + 3.2, ops=[], t0=now, fam="wake")
                        waking = wake_blink.Waking(now, VISION_ASK, VISION_CLEAR)
                    sleepy_until = 0.0
                asleep = now_asleep
                if now >= next_room - 9:  # media state, checked with the room reading
                    try:
                        media_on = not get_json("/api/daemon/status").get("media_released", True)
                    except Exception:
                        pass
            elif tried:
                if daemon_ok:
                    log("daemon not reachable")
                daemon_ok = False
                backend_guard.down()         # a stopped motor loop is restarted, not waited on

        comp.tick(now, asleep, daemon_ok, media_on)
        if daemon_ok and asleep is not None and state is not None:
            comp.watch_motion(now, state, asleep)
            state = None                       # judge each reading once
        if clips is not None:
            for look in clips.tick(comp.app_running):
                eyes.raw(look)

        # --- room brightness every 10 s, only while the camera is streaming ---
        if now >= next_room:
            next_room = now + 10
            ev = None
            if sensor and media_on:
                lvl, ev = room_level(sensor)
                if lvl is not None and abs(lvl - room_target) > 0.03:
                    log(f"room light ev {ev} -> eye level {lvl * 0.87:.2f}")
                    room_target = lvl
            if comp.chirps is not None or SURROUNDINGS is not None:
                surroundings_tick(comp, now, ev)
        # glide toward the target over about 30 s, but not mid-sentence
        if not (convo and convo[0] == "speak"):
            room += (room_target - room) * 0.0033

        # --- events from the conversation app ---
        while not q.empty():
            kind, g = q.get()
            if kind in TALK_KINDS:
                comp.activity()
            if kind == "emotion":
                name = g[0].strip("'\"")
                # The app may name a bare intent ("sad") instead of a move ("sad1").
                base = re.sub(r"\d+$", "", name.lower().replace(" ", "_"))
                key = name if name in EMO else next((k for k in (base + "1", base + "2", base, ALIAS.get(base)) if k in EMO), None)
                if key is None:
                    key = next((k for k in EMO if k.startswith(base)), None)
                fam, look = EMO[key] if key else ("curious", EMO["curious1"][1])
                dur = EMO_DUR.get(key or name, 4.0)
                log(f"emotion {name} -> {fam}")
                if fam == "sleep":
                    sleepy_until = now + 30
                    overlay = None
                    ramp = ((eyes.sent.get("i") or 0.6) / max(room, 0.01), SLEEPY["i"], now, 8.0, SLEEPY)
                else:
                    overlay = dict(look=look, until=now + dur, ops=script(fam, dur), t0=now, fam=fam)
            elif kind == "dance":
                name, rep = g[0], int(g[1])
                dur = DANCE_DUR.get(name, 2.1) * max(1, rep) + 0.5
                log(f"dance {name} x{rep}")
                overlay = dict(look=L("RED", 0.95, 0.2), until=now + dur, ops=[(0.0, "PARTY")], t0=now, fam="party")
            elif kind == "tool" and g[0] in ("stop_dance", "stop_emotion"):
                overlay = None
            elif kind in ("sleepmove",) or (kind == "tool" and g[0] == "go_to_sleep"):
                log("getting sleepy")
                sleepy_until = now + 30
                overlay = None
                convo = None
                listening = listening_sign(comp, "off going to sleep", now, listening)
                ramp = (IDLE["i"], SLEEPY["i"], now, 3.0, SLEEPY)
            elif kind in ("pipeline", "session", "ready"):
                if READY.note(kind):
                    log("ready to talk")
                    CUE.ready()
                    eyes.raw("ACK")
            elif kind == "home":
                word, rest = g
                since = (time.monotonic() - comp.home.woke_at) * 1000
                if word in ("CLOSED", "SLEEP"):
                    comp.heard_room = None       # the conversation is over, however it ended
                if word == "MIC":
                    log(f"microphone open {since:.0f} ms after the wake")
                elif word == "HEARING":
                    log(f"ready to talk (Home hears you {since:.0f} ms after the wake)")
                    comp.stats().ready(since)
                    comp.home_hearing()
                    comp.reconnected()
                    eyes.raw("ACK")
                elif word == "STATE":
                    convo = home_state(comp, eyes, rest, now, convo)
                elif word == "POSE":
                    listening = listening_sign(comp, rest, now, listening)
                elif word == "LISTEN":
                    comp.reply_expected(rest)
                elif word == "TRACE":
                    comp.home.tracing = rest.startswith("on")
                    comp.home.keep_words = rest == "on words"
                    if rest == "off":
                        record_turn("", "", False)
                elif word in ("USER", "ASSISTANT"):
                    comp.activity()
                    if comp.home.keep_words:
                        record_turn(word, rest, True)
                    elif not comp.home.tracing:
                        record_turn(word, rest, False)
                    if word == "USER":
                        last_heard = (rest, time.monotonic())
                        comp.reply_answered()
                        eyes.raw("ACK")
                elif word == "MOOD":
                    mood_look = reply_clips.MOOD_CLIPS.get(rest)
                    if mood_look and mood_look[0] in EMO:
                        fam, look = EMO[mood_look[0]]
                        log(f"reply mood {rest} -> {fam}")
                        overlay = dict(look=look, until=now + reply_clips.CUT_S, ops=script(fam, reply_clips.CUT_S), t0=now, fam=fam)
                elif word == "SAY":
                    comp.say_aloud(rest)
                elif word == "DANCE":
                    log(f"music dance {rest}")
                elif word == "LOOK":
                    log("a held look in the conversation: listening pose on, MaiPai Home told (look)")
                    comp.activity()          # the eyes and the sound came with the pose (the POSE line just before this one)
                elif word == "UP":
                    log(f"Home voice client is up ({rest})")
                    comp.room_talk(False)     # a new client has heard no hub ask: off until one does
                elif word == "HOME":
                    comp.home_status(rest)
                elif word == "ROOMTALK":
                    comp.room_talk(rest == "on")
                elif word == "HEARINGHELP":
                    comp.hearing_help(rest)
                elif word == "ANSWERED":
                    comp.home_answered()
                elif word == "CLOSED" and (comp.home.active or comp.home.trying):
                    convo = None
                    listening = listening_sign(comp, "off the conversation closed", now, listening)
                    comp.home_closed(rest)
                elif word == "VOLUME":
                    set_owner_volume(rest)
                elif word == "ENGAGED":
                    comp._run(comp.soft_engaged)
                elif word == "SLEEP" and rest == "soft_drop" and comp.home.active:
                    comp._run(comp.soft_dropped)
                elif word == "SLEEP" and comp.home.active:
                    why = sleep_why(rest, last_heard, time.monotonic())
                    last_heard = None
                    comp._run(comp._quiet if rest == "quiet" else comp._sleep_home, why, 0.3)
            elif kind == "camera":
                eyes.raw("STARTLE")
            elif kind == "volume" or kind == "tracking":
                if kind == "volume":
                    VOICE_VOLUME["at"] = time.monotonic()
                eyes.raw("ACK")
            elif kind == "user":
                if clips is not None:
                    clips.heard("user")
                comp.activity()
                eyes.raw("ACK")
                convo = ("think", now + 8)
            elif kind == "barge":
                comp.activity()
                eyes.raw("ACK")
                convo = ("listen", now + 6)
            elif kind == "audio":
                if clips is not None:
                    clips.heard("audio")
                convo = ("speak", now + 6)
            elif kind == "assistant":
                if clips is not None:
                    clips.heard("audio")
                text = g[0]
                convo = ("speak", now + 1.0 + len(text) / 14.0)
            elif kind == "motor":
                GUARD.seen(g[0])
            elif kind == "antenna" or kind == "appstart":
                if GUARD.faulted:                 # a stuck antenna reads as a touch: end the app, move nothing
                    comp._run(lambda: post("/api/apps/stop-current-app"))
                    continue
                READY.note(kind)
                comp.cue_begin()
                if comp.home is not None and kind == "antenna":
                    comp.antenna_at = now
                    comp._run(comp._antenna_home)
                elif comp.home is not None and kind == "appstart" and now - comp.antenna_at <= ANTENNA_APPSTART_WINDOW:
                    comp._run(comp._antenna_home)
                elif comp.home is not None and kind == "appstart":      # the first wake after a restart starts it too
                    comp._run(stop_stock_app)
                else:
                    comp.antenna()
            elif kind == "appstop":
                READY.note(kind)
                convo = None
                overlay = None

        if convo and now > convo[1]:
            convo = None
        if listening is not None and now > listening:       # the body ends a pose within 30 s and says so: this is a lost line
            listening = listening_sign(comp, f"off no end came in {LISTEN_EYES_S:g} s", now, listening)
        if overlay and now > overlay["until"]:
            overlay = None
        if sleepy_until and now > sleepy_until and not asleep:
            sleepy_until = 0.0

        # --- pick the look ---
        GUARD.tick()
        heat_line(comp, asleep)
        comp.stock_tick()
        if not daemon_ok:
            look, ctx = ERROR, "daemon down"
        elif GUARD.faulted:
            look, ctx = ERROR, "motor stuck"
        elif safety_alarm.ACTIVE.is_set():
            look, ctx = ALARM, "safety alarm"       # asleep or awake: an alarm is shown
        elif heat_fault():
            look, ctx = ERROR, "too hot"            # asleep or awake: a heat fault is shown (H9)
        else:
            kind_now = look_kind(eyes_resting(asleep, (state or {}).get("control_mode"), listening, convo, comp.handled), sleepy_until, listening, overlay, CUE.connecting(now), convo,
                                 offline=comp.home is not None and (comp.reconnecting() or comp.home_gone))
            if kind_now == "asleep":
                look, ctx = OFF, "asleep"
            elif kind_now == "getting sleepy":
                look, ctx = SLEEPY, "getting sleepy"
            elif kind_now == "listen":
                look, ctx = LISTEN, "listen"
            elif kind_now == "offline":
                look, ctx = offline_look(now), "cannot reach Home"
            elif kind_now == "overlay":
                look, ctx = overlay["look"], f"emotion/dance {overlay['fam']}"
            elif kind_now == "connecting":
                look, ctx = L("WHITE", round(round(CUE.pulse_level(now) / 0.02) * 0.02, 2)), "connecting"
            elif convo:
                look, ctx = {"listen": LISTEN, "think": THINK, "speak": SPEAK}[convo[0]], convo[0]
            else:
                look, ctx = idle_look(now), "idle"

        if ramp:
            i0, i1, t0, dur, rlook = ramp
            k = min(1.0, (now - t0) / dur)
            if rlook is look or rlook == look:
                look = dict(look, i=round(i0 + (i1 - i0) * k, 2))
            if k >= 1.0:
                ramp = None

        eyes.check(ctx)
        if eyes.ok:
            if asleep or ctx == "asleep":
                eyes.apply(OFF, room, fade=1.5)
            else:
                party = overlay and any(op == "PARTY" for _, op in overlay["ops"])
                if party:
                    if now >= party_step:
                        step = int((now - overlay["t0"]) * 2)
                        party_step = now + 0.5
                        col = "WHITE" if overlay["fam"] == "electric" and step % 3 == 2 else RAINBOW[step % 6]
                        look = dict(look, c=col)
                        eyes.apply(look, room, fade=0.15)
                        if step % 4 == 3 and overlay["fam"] != "sweep":
                            eyes.raw("BLINK")
                else:
                    eyes.apply(look, room, fade=0.6)
                # timed one-shots for the current emotion
                if overlay:
                    t = now - overlay["t0"]
                    due = [o for o in overlay["ops"] if o[0] <= t and o[1] != "PARTY"]
                    for o in due:
                        overlay["ops"].remove(o)
                        op = o[1]
                        if op in ("BLINK", "ACK", "STARTLE"):
                            eyes.raw(op)
                        elif op == "LONGBLINK":
                            eyes.raw("INTENSITY 0.02")
                            eyes.sent["i"] = None
                            overlay["ops"].append((t + 0.45, "RESTORE"))
                        elif op == "DIP":
                            eyes.raw("INTENSITY 0.25")
                            eyes.sent["i"] = None
                            overlay["ops"].append((t + 0.2, "RESTORE"))
                        elif op == "FADEOFF":
                            ramp = (look["i"], 0.0, now, 2.0, overlay["look"])
                        elif op == "FADEON":
                            ramp = (0.0, overlay["look"]["i"], now, 0.6, overlay["look"])
                        elif op == "RESTORE":
                            eyes.sent["i"] = None
                if waking:
                    if waking.done(now):
                        waking = None
                    elif waking.blink(now):
                        eyes.raw("BLINK")
                # natural blinking, not while listening, asleep or partying
                quiet = listening is not None or (convo and convo[0] == "listen") or (overlay and overlay["fam"] in ("curious", "party", "electric", "sweep"))
                if comp.blinks is not None:
                    blink = comp.blinks.due(now, bool(convo) and convo[0] == "speak")
                else:
                    blink = now >= next_blink
                    if blink:
                        next_blink = now + random.uniform(1 if not sleepy_until else 4, 20 if sleepy_until else 12)
                if blink:
                    if not quiet:
                        eyes.raw("BLINK")
                        if random.random() < 0.13:
                            time.sleep(0.25)
                            eyes.raw("BLINK")
        time.sleep(0.05)


def stop_children(run=subprocess.run, kill=os.kill):
    """Terminate this process's own children before it replaces itself: exec keeps the pid, so a child would go on running beside its successor."""
    try:
        found = run(["pgrep", "-P", str(os.getpid())], capture_output=True, text=True, timeout=5).stdout.split()
    except (OSError, subprocess.SubprocessError) as ex:
        log(f"could not list the child processes: {ex}. Restart the robot if two copies run.")
        return
    for pid in found:
        try:
            kill(int(pid), signal.SIGTERM)
        except (OSError, ValueError):
            pass                    # already gone


def run_until_done(run=None, pause=time.sleep, restart=None, stop=None):
    """Run once; after a crash, replace this process so child processes and watcher threads cannot accumulate."""
    import traceback
    run = run or main
    try:
        run()
    except Exception:
        log("CRASH, restarting in 5 s: " + traceback.format_exc())
        pause(5)
        (stop or stop_children)()
        if restart is None:
            restart = lambda: os.execv(sys.executable, [sys.executable, *sys.argv])
        restart()


if __name__ == "__main__":
    run_until_done()
