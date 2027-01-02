"""MaiPai Home voice on the robot: the body half of a full duplex conversation.

Part of the MaiPai Agent, used when the brain option is Home (AGENT_BRAIN_MODE=home).
The kit service starts this once and keeps it running while the robot sleeps, so a wake
costs no program start: the libraries are loaded and the sign-in is already done. On
"wake" it opens the microphone, connects to Home's /api/voice/duplex and streams. Home
owns speech recognition, the model, the voice and the talk-over rules; this file only
moves audio and reports how much of a reply reached the speaker.

Commands, one per line on stdin:   wake [degrees to face] [by=who] [room={numbers}] | reconnect | mic | sleep | quit   (end of input also quits)
  reconnect is the kit's retry while Home is away: connect first; the microphone opens only after Home answered and "mic" came
Events, one per line on stdout:
  UP paired|unpaired        started; whether a pairing token is saved
  MIC <ms>                  the microphone is open, ms after "wake"; what is said from here on is kept for Home
  HEARING <ms>              the first microphone audio reached Home, ms after "wake"
  STATE listening|thinking|speaking
  USER <text>               what Home heard, once final
  ASSISTANT <text>          what Home said
  SLEEP                     sleep was asked for (Home's sleep command, or "sleep" on stdin)
  SLEEP quiet               the idle clock ended the session because no one talked
  CLOSED <reason>           the session ended; the reason says what to do when it is a fault
  HOME away|back            the check-in found Home unreachable, or reachable again
  ROOMTALK on|off           Home's session_start asks for the four room numbers, or no longer does
  HEARINGHELP on|off <why>  what Home last said about hearing help, for the robot dashboard's room card
  ANSWERED                  a "reconnect" reached Home; the client waits for "mic" before it opens the microphone
"""
import asyncio
import functools
import json
import math
import os
import queue
import re
import shlex
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

import numpy as np
from maipai_bot_host import identity, turn_clock
from maipai_bot_host.link.signed_request import signed_request
from maipai_bot_host.aim import AimLimits, geometry_hello
from maipai_bot_host.speech.duplex import DuplexClient, DuplexFault, DuplexHandler, DuplexPlayer, hold, ws_url  # noqa: F401  (the agent and its tests read ws_url here)

from maipai_bot_host.presence.overheard_wire import OverheardClip, send as send_overheard

from maipai_bot_host.presence import room_talk_view, source_feed
from maipai_bot_host.presence.habituation import SoundHabituation
from maipai_bot_host.presence.handling_reaction import OwnMotion
from maipai_bot_host.speech import duplex_wire
from maipai_bot_host.presence.source_feed import CLIP_MAX_S, CLIPS_PER_SESSION  # noqa: F401  (the tests read them here)

import body_features
import home_clips
import care_mood_unit
import dashboard_link
import daemon_link
import head_control
import home_pair
import home_ports
import motion_gate
import owner_volume
import reply_listen
import room_file
import self_voice
import speaker
import home_shows
from maipai_bot_host import mind_tap

RATE = 16000
HERE = os.path.dirname(os.path.abspath(__file__))
BLOCK_MS = 20
FRAMES = RATE * BLOCK_MS // 1000
CAPTURE_CHANNELS = 2
MIC_CHANNEL = 1          # the processed (echo canceled) tap of the Reachy Mini Audio card
LEAD_S = 0.06            # audio kept ahead of the speaker; a cut or a slow-down lands within this plus one block
REPORT_S = 0.1
MIC_RELEASE_S = 3.0     # after a retry reached Home, how long the client waits for the kit to free the microphone
HELD_BLOCKS = 250        # microphone blocks kept while Home connects (5 s), so the first words are not lost
DUPLEX_PATH = "/api/voice/duplex"
ENDPOINT = "reachy"
CAPTURE = f"arecord -q -D reachymini_audio_src -f S16_LE -r {RATE} -c {CAPTURE_CHANNELS} -t raw"
HOME_WAIT_S = 4.0           # Home's reply waits this long for a lower-priority sound (a cue, a canned line) to end, then plays
HOME_TTL_S = 3.0           # Home's lease on the speaker, renewed with every block
HOME_HOLD_S = 0.6          # let go this long after the last block
PLAYBACK = f"aplay -q -D reachymini_audio_sink -f S16_LE -r {RATE} -c 2 -t raw --buffer-time=100000"
PAIR_HINT = "run ~/maipai-agent/.venv/bin/python ~/maipai-agent/home_pair.py on the robot and approve the code in Home"
LINE_DIR = "/tmp/maipai-lines"      # where a line Home recorded for a moment of being handled lands
CAMERA_HFOV_DEG = 75.0  # measured from real frames at 1280x720; see design-lessons
CAMERA_VFOV_DEG = 44.0  # measured; see design-lessons


HELLO_CAPABILITIES = ("go_on_cue", "playout_buffer")     # what this robot understands or does; Home changes nothing it did not ask for


def geometry_hello_for_robot():
    return geometry_hello(CAMERA_HFOV_DEG, CAMERA_VFOV_DEG, AimLimits(
        -motion_gate.YAW_LIMIT_DEG, motion_gate.YAW_LIMIT_DEG,
        motion_gate.PITCH_MIN_DEG, motion_gate.PITCH_MAX_DEG, home_body_free_speed()))


def home_body_free_speed():
    from home_body import FREE_MOVE_DEG_PER_S
    return FREE_MOVE_DEG_PER_S


def emit(line):
    print(line, flush=True)


def mic_channel(raw, channels=CAPTURE_CHANNELS, channel=MIC_CHANNEL):
    """Keep only the processed microphone channel of the interleaved capture."""
    return np.frombuffer(raw, "<i2").reshape(-1, channels)[:, channel].astype("<i2").tobytes()


WIRELESS = "/proc/net/wireless"
WLAN = "wlan0"           # the Reachy Mini Wi-Fi interface, as the kernel names it
BOARD = "reachy-mini"
ROUTE_SECONDS = 0.5       # how long to wait for proof that Home really sits behind that address


def host_of(base):
    """The host name behind a Home address, without scheme, path or port."""
    authority = base.partition("://")[2].partition("/")[0]
    return authority.rsplit(":", 1)[0] if ":" in authority else authority


def checkin_mood():
    """The care mood record for the check-in (care_mood_unit.py), or None when it cannot be read."""
    try:
        return care_mood_unit.DEFAULT.record()
    except Exception:
        return None


def local_ip(base):
    """The address this robot uses to reach Home, or None when no route exists."""
    host = host_of(base)
    tail = base.partition("://")[2].partition("/")[0]
    try:
        port = int(tail.rpartition(":")[2])
    except ValueError:
        port = 80
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect((host, port))
            found = probe.getsockname()[0]
        finally:
            probe.close()
    except OSError as exc:
        print(f"no local address for {base} ({exc}); check the network", file=sys.stderr, flush=True)
        return None
    # A datagram connect only shows some interface could answer, so ask for a real connection too.
    try:
        route = socket.create_connection((host, port), ROUTE_SECONDS)
        route.close()
    except OSError as exc:
        print(f"{found} cannot reach Home at {base} ({exc}); check that Home is on", file=sys.stderr, flush=True)
        return None
    return found


def signal_level(path=WIRELESS, interface=WLAN):
    """Wi-Fi link quality for one interface from /proc/net/wireless, or None when it is not there.

    The kernel line reads " wlan0: 0000   70.  -40.  -256  0 ...": status, link, level, noise, then counters.
    """
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    for line in lines:
        name, _, rest = line.strip().partition(":")
        if name != interface:
            continue
        columns = rest.split()
        if len(columns) < 3:
            return None
        try:
            return int(round(float(columns[2])))      # status, link, level, noise, counters
        except ValueError:
            return None
    return None


def device_name():
    """A stable name for this robot, so Home can tell two robots apart."""
    try:
        with open("/etc/machine-id") as f:
            return f.read().strip()[:12] or ENDPOINT
    except OSError:
        return ENDPOINT


STARE_POLL_S = 0.05     # how often the client asks the body for a held look; at 0.2 s a wake waited up to 0.2 s here (2026-12-22)


async def send_stare(socket):
    """Tell Home a held look woke it, so the next words are for the robot with no name."""
    await socket.send(json.dumps({"type": "woke", "woke": "stare"}))


Player = DuplexPlayer      # the played-position tracker is shared by every bot (maipai_bot_host.speech.duplex)


PIPE_QUEUE = 50           # lines waiting for the body helper; when full the oldest audio line goes, never a command


class BodyFeatures(body_features.BodyFeatures):
    """Run the daemon's installed Reachy SDK in its own Python process."""

    def set_stare(self, on, sensitivity="medium"):
        type(self).stare = (bool(on), sensitivity)
        if self.proc and self.proc.poll() is None:
            self._enqueue(json.dumps({"command": "stare", "on": bool(on), "sensitivity": sensitivity}) + "\n")

    def set_hand_gestures(self, on):
        type(self).hand_gestures = bool(on)
        if self.proc and self.proc.poll() is None:
            self._enqueue(json.dumps({"command": "hand_gestures", "on": bool(on)}) + "\n")

    def set_gaze_interest(self, on):
        """Remember the setting and tell a running body helper (a new one reads it from its environment)."""
        type(self).gaze_interest = bool(on)
        if self.proc and self.proc.poll() is None:
            self._enqueue(json.dumps({"command": "gaze_interest", "on": bool(on)}) + "\n")

    def set_follow_gaze(self, line):
        type(self).follow_gaze = line
        if self.proc and self.proc.poll() is None:
            self._enqueue(json.dumps(line) + "\n")

    def set_liveliness(self, level):
        """The body helper reads the saved level when it starts, so only a running one is told."""
        if self.proc and self.proc.poll() is None:
            self._enqueue(json.dumps({"command": "liveliness", "level": level}) + "\n")

    def set_smile_reflex(self, on):
        type(self).smile_reflex = bool(on)
        if self.proc and self.proc.poll() is None:
            self._enqueue(json.dumps({"command": "smile_reflex", "on": bool(on)}) + "\n")

    def _start_writer(self):
        """One writer per process drains that process's own queue onto its stdin, so callers never wait on the pipe."""
        proc = self.proc
        lines = self.lines = queue.Queue(maxsize=PIPE_QUEUE)      # a fresh queue per session: old writers stay out

        def write_lines():
            while True:
                try:
                    line = lines.get()
                except (OSError, ValueError):
                    return
                if line is None:
                    return
                try:
                    proc.stdin.write(line)
                    proc.stdin.flush()
                except (OSError, ValueError, AttributeError):
                    pass

        self._writer = threading.Thread(target=write_lines, daemon=True)
        self._writer.start()

    def start(self, base, cookie):
        if not self.enabled or (self.proc and self.proc.poll() is None):
            return
        here = os.path.dirname(os.path.abspath(__file__))
        python = daemon_link.apps_python()
        read_fd, write_fd = os.pipe()
        try:
            self.proc = subprocess.Popen(
                [python, "-u", os.path.join(here, "home_body.py")],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=None, text=True, bufsize=1,
                pass_fds=(write_fd,),
                env=dict(os.environ, AGENT_HOME_URL=base, AGENT_HOME_COOKIE=cookie, AGENT_GAZE_INTEREST="1" if type(self).gaze_interest else "0",
                         AGENT_SMILE_REFLEX="1" if type(self).smile_reflex else "0",
                         AGENT_HAND_GESTURES="1" if type(self).hand_gestures else "0",
                         AGENT_FOLLOW_GAZE=json.dumps(type(self).follow_gaze) if type(self).follow_gaze else "",
                         AGENT_STARE_FD=str(write_fd),
                         AGENT_WAKE_STARE="1" if type(self).stare[0] and not type(self).camera_off else "0",
                         AGENT_WAKE_STARE_SENSITIVITY=type(self).stare[1]))
        except OSError:
            os.close(read_fd)
            os.close(write_fd)
            self.proc = None
            return
        os.close(write_fd)
        self.pose_lost("the body helper restarted")      # a new body helper starts with the pose down
        old = getattr(self, "stare_fd", None)
        if old is not None:
            try:
                os.close(old)
            except OSError:
                pass
        self.stare_fd = read_fd
        self._start_writer()

    def take_stare(self):
        """True once per look to wake: the body said somebody held a look at the robot."""
        fd = getattr(self, "stare_fd", None)
        if fd is None:
            return False
        try:
            os.set_blocking(fd, False)
            words = os.read(fd, 256).split()
        except OSError:
            return False
        if b"pose_off" in words:       # the body let the pose go by itself: the kit's eyes leave cyan with it
            self.pose_up = False
            emit("POSE off the body ended it")
        return b"stare" in words

    heard_sent = -1e9               # when the body was last told someone is speaking
    heard_polls = 0                 # polls in a row that heard speech: a click or a bump is one
    head_deg = None                 # defaults for the follows-the-head rules, so a bare instance works
    sound_direction = None          # (time, degrees) of the last loud sound that was not speech
    ignore_until = 0.0
    turn_log = ()
    _turn_clock_made = None

    def __init__(self, enabled=True):
        self.enabled = enabled
        self.proc = None
        self.lines = queue.Queue(maxsize=PIPE_QUEUE)
        self._writer = None
        self.turn_samples = []          # (monotonic time, target degrees) from the direction poller
        self.speech_onset = SpeechOnset()
        self.voice_guard = self_voice.SelfVoiceGuard()   # remembers what the robot played, to tell its own voice from a person
        self.loudspeaker = False        # a loudspeaker-like source is flagged (a screen or a speaker playing sound): speech with no face is not confirmed
        self.mic = MicActivity()        # fed by the microphone loop, read by the direction loop
        self.turned = False             # one early turn per stretch of speech
        self._why = None                # the last reason logged for no turn
        self.last_target = None         # (monotonic time, degrees) of the last turn sent
        self._last_lock_target = None   # speaking lock belongs to this body process
        self._heard_target = None       # voice bearing belongs to this conversation
        self.quiet_wake = False         # a soft-word wake: no head move until Home answers
        self._said_bearing = None       # where the words of a quiet wake came from
        self.turning_until = 0.0        # readings taken while the head moves are motor noise
        self.prev_target = None         # the turn before last_target, to tell a reversal from a continuation
        self.last_scan = None           # monotonic time of the last scan asked for
        self.home_listening = False
        self.head_deg = None            # where the head pointed at the last poll
        self.body_motion = OwnMotion(math.radians(HEAD_MOVING_DEG) / DOA_POLL_S, OWN_NOISE_TAIL_S)
        self.antenna_motion = OwnMotion(ANTENNA_MOVING_RAD_S, OWN_NOISE_TAIL_S)
        self.turn_log = []              # (time, offset of the target from the head) of the turns sent, for the follows-the-head check
        self.ignore_until = 0.0         # no voice turn until then: the reading followed the head
        self.last_angle = None          # the daemon's last raw angle, to tell a held value from a new reading
        self.angle_changed_at = None    # when the angle last differed from the one before
        self.loud_onset = None          # when the current loud stretch began, or None while quiet
        self.reflex_done = False        # this loud stretch already earned its glance (or could not)
        self.last_burst_log = -1e9      # when the last burst line was printed
        self.last_reflex = -1e9         # when the last glance toward a sound was sent
        self.habituation = SoundHabituation()   # a side that keeps making noise stops being news
        self.stale_side = False         # the current loud stretch comes from such a side

    def on_poll(self, now, doa, full, mic_active, own_voice, loud=False, impulse=False, burst=None):
        """One direction poll: re-arm on silence, record a fresh reading, maybe turn early. Pure of the clock."""
        daemon = bool(doa.get("speech_detected")) if isinstance(doa, dict) else False
        self.pose_when_played()
        # Every time someone starts speaking while Home listens and the signs are down, they come back (owner, 2027-01-01: they
        # came back once per listening stretch, so later words in an open conversation got none). "Speaking" is the rule that
        # keeps a pose up, HEARING_POLLS speech polls in a row: one speech poll raised a pose that nothing then kept, so in a
        # room with steady sound the signs went on for 8 s and off again for minutes (seen on the robot, 2027-01-01).
        self.speech_polls = self.speech_polls + 1 if daemon and not own_voice and now >= self.turning_until else 0
        if (self.floor_allows_speech_signs() and self.home_listening and self.speech_polls >= HEARING_POLLS
                and not self.pose_up and self._pose_due is None):
            self.listen_pose(True, "Home is listening and the robot hears speech")
        hearing = (daemon or mic_active) and not own_voice and now >= self.turning_until     # motors are not a voice
        self.heard_polls = self.heard_polls + 1 if hearing else 0
        if self.heard_polls >= HEARING_POLLS and now - self.heard_sent >= HEARING_EVERY_S:
            self.heard_sent = now
            self._command("hearing")    # someone is present; the listening pose is not tied to this
        if self.speech_onset.update(daemon or mic_active, now):
            self.turned = False         # speech after at least LOOK_ONSET_S of quiet: a new utterance
        angle = doa.get("angle") if isinstance(doa, dict) else None
        if angle is not None and angle != self.last_angle:
            self.angle_changed_at = now
        if loud and self.loud_onset is None:
            self.loud_onset = now
            self.stretch_onset, self.stretch_reacted = now, False
            self.stale_side = False
        try:
            self.head_deg = math.degrees(float(full["head_pose"]["yaw"]))
        except (KeyError, TypeError, ValueError):
            pass
        self.mask_own_motion(full, now)
        if own_voice:                   # the robot's own voice is not a direction
            self.turning_until = max(self.turning_until, now + OWN_NOISE_TAIL_S)
            self.last_angle = angle
            return
        # A stuck register says nothing about where the sound is, and neither does a reading taken over the motors.
        bearing = doa if self.bearing_live(now) and now >= self.turning_until else None
        target = head_target_deg(bearing, full, mic_active)
        if target is not None:
            self.note_direction(now, target, angle=angle, daemon=daemon)
            self.turn_early(now)
        elif loud:                      # a loud sound that is not (yet) speech: remember where it came from; only the antennas answer
            heard = head_target_deg(bearing, full, True)
            if heard is not None:
                self.sound_direction = (now, heard)
                self.stale_side = not self.habituation.note(now, math.radians(heard))
            if not self.stale_side and not self.reflex_done and now >= self.turning_until and now - self.last_reflex >= SOUND_REFLEX_GAP_S:
                self.reflex_done = True
                self.stretch_reacted = True
                self.last_reflex = now
                mind_tap.event("sense", "heard_sound", lambda: "a loud sound that is not speech")
                self._noise_cue(now)
        decision = "no reaction"
        if impulse and not own_voice and not daemon:
            decision = self._sudden_sound(now, doa, full)
        if burst is not None and now - self.last_burst_log >= BURST_LOG_GAP_S:
            self.last_burst_log = now
            fresh = self.angle_changed_at is not None and self.angle_changed_at >= getattr(self, "stretch_onset", now) - SOUND_ANGLE_LEAD_S
            print(f"sound: burst peak={burst['peak']:.0f} floor={burst['floor']:.0f} rise={burst['rise_s']:.2f} s length={burst['length_s']:.2f} s "
                  f"bearing={'fresh' if fresh else 'held'}, " + (decision if burst["impulse"] else f"no reaction, not sudden: {burst['why']}"),
                  file=sys.stderr, flush=True)
        if not loud:
            self.loud_onset, self.reflex_done = None, False
        self.last_angle = angle

    def mask_own_motion(self, full, now):
        """The one own-motion mask for sound: while any part of the body moves (head, body turn, antennas) and for
        OWN_NOISE_TAIL_S after, the motors are what the microphones hear."""
        try:
            pose = full["head_pose"]
            joints = (float(pose.get("roll", 0.0)), float(pose.get("pitch", 0.0)), float(pose["yaw"]), float(full.get("body_yaw") or 0.0))
        except (AttributeError, KeyError, TypeError, ValueError):
            joints = None
        for motion, angles in ((self.body_motion, joints), (self.antenna_motion, _angles(full, "antennas_position"))):
            if motion.update(None, angles, None, now):
                self.turning_until = max(self.turning_until, motion.until)

    def bearing_live(self, now):
        """False once the daemon has given the same angle for STUCK_ANGLE_S: it is holding an old value, not hearing one."""
        return self.angle_changed_at is None or now - self.angle_changed_at < STUCK_ANGLE_S

    def _noise_cue(self, now):
        """Noise earns the antennas only: speech turns the head, a sentence the body (turn_early and the thinking turn)."""
        self.command({"command": "noise"})
        self.turning_until = max(self.turning_until, now + NOISE_SETTLE_S)
        print("sound: noise, antennas only", file=sys.stderr, flush=True)

    def _sudden_sound(self, now, doa, full):
        """A clap, a door or a laugh just ended. The antennas answered it at its onset, or answer it now."""
        if getattr(self, "stretch_reacted", False):
            return "answered at its onset"
        if getattr(self, "stale_side", False):
            why = "this side keeps making noise"
        elif now - self.last_reflex < SOUND_REFLEX_GAP_S:
            why = "too soon after the last one"
        elif self.turning_until > getattr(self, "stretch_onset", now):
            why = "the body was moving"
        else:
            self.last_reflex = now
            self.stretch_reacted = True
            self._noise_cue(now)
            return "antennas"
        print(f"sound: sudden but no reaction, {why}", file=sys.stderr, flush=True)
        return f"no reaction, {why}"

    def recent_direction(self, now, within_s=None):
        """The newest direction reading (degrees) taken within within_s, or None. A sound with no bearing of its own uses it."""
        within_s = SOUND_DIRECTION_S if within_s is None else within_s
        fresh = [(t, v) for t, v in self.turn_samples if now - t <= within_s]
        if self.sound_direction is not None and now - self.sound_direction[0] <= within_s:
            fresh = sorted(fresh + [self.sound_direction])
        return fresh[-1][1] if fresh else None

    def note_direction(self, when, target, angle=None, daemon=True):
        """Keep one direction reading for the turn decision; only the last few seconds matter.

        When only the microphone says speech (daemon False), an angle equal to the last one is the daemon holding
        its old value, not a new reading, and does not count."""
        if when < self.turning_until:
            return
        if not daemon and angle is not None and angle == self.last_angle:
            return
        self.turn_samples = [(t, v) for t, v in self.turn_samples if when - t <= TURN_WINDOW_S]
        self.turn_samples.append((when, target))

    def state(self, value, now=None):
        """Tell the body helper which conversation state Home is in, so it can move with it."""
        if not self.proc or self.proc.poll() is not None:
            return
        mind_tap.mode(value, "Home state message")
        self.home_listening = value == "listening"
        if value == "thinking":
            self.turn_clock.start(now)
        elif value == "speaking":
            self.turn_clock.first_sound(now)
        elif value == "listening":
            self.turn_clock.end(now)
        if value == "speaking":
            heard = getattr(self, "_heard_target", None)
            if heard is None:
                heard = getattr(self, "_said_bearing", None)
            locked = getattr(self, "_last_lock_target", None)
            if heard is not None and (locked is None or abs(heard - locked) >= 45.0):
                self.send_turn(heard, time.monotonic(), lock=True)
                self._last_lock_target = heard
            self._command("speak")
        elif value in ("listening", "thinking"):
            if value == "listening":
                self._why = None            # only a stretch of silence re-arms the early turn, not every listening
            if value == "thinking":
                heard = None
                self._heard_target = None
                now = time.monotonic() if now is None else now
                target = stable_target(self.turn_samples, now)
                fresh = [reading for when, reading in self.turn_samples if now - when <= TURN_WINDOW_S]
                if target is None and len(fresh) == 1 and not self.turned:
                    target = fresh[0]       # a short sentence gives one reading; the face and the look-around correct it
                if target is not None and self.last_target is not None and now - self.last_target[0] < THINKING_TURN_GAP_S:
                    print("turn: thinking turn skipped, the head turned a moment ago", file=sys.stderr, flush=True)
                elif target is not None:
                    clear = self.is_clear(target, now)
                    heard = target
                    self._heard_target = target
                    vetted = self.vet_voice_turn(target, now, clear)
                    if vetted is not None:
                        print(f"turn: samples={len(fresh)} spread=[{min(fresh):.1f},{max(fresh):.1f}] "
                              f"target={vetted:.1f}", file=sys.stderr, flush=True)
                        self.send_turn(vetted, now, clear)
                else:
                    print(f"turn: no target (samples={len(fresh)})", file=sys.stderr, flush=True)
                # She was spoken to (Home thinks only about words meant for her, never a TV): look for them if no face is in view.
                if getattr(self, "last_scan", None) is None or now - self.last_scan >= SCAN_GAP_S:
                    self.last_scan = now
                    if heard is None:
                        heard = getattr(self, "_said_bearing", None)
                    self._enqueue(json.dumps({"command": "scan"} if heard is None else {"command": "scan", "yaw": round(heard, 1)}) + "\n")
                    self.turned = False      # a search is under way: the next voice may turn the head and end it
            self._command(value)
        # The antennas show one thing: the robot is listening to you. Off while Home thinks or speaks; on again when it has
        # answered and waits for more. A thought that ended in no answer (a TV, talk meant for someone else) does not raise
        # it: in a noisy room that kept the pose up for the whole conversation (owner, 2026-12-21).
        if value == "speaking":
            self._answered = True
        if value == "listening" and self.floor_known:
            self._answered = False
            if self.floor_open:                  # the floor says when; the answer's last word says from when
                self._pose_due = f"Home's floor is open for {self.floor_s:g} s" if self.floor_s else "Home's floor is open"
                self.pose_when_played()
        elif value == "listening" and getattr(self, "_answered", False):
            self._answered = False
            self._pose_due = "Home answered and listens again"
            self.pose_when_played()
        elif value in ("thinking", "speaking"):
            self._pose_due = None
            self.listen_pose(False, f"Home is {value}")

    @property
    def turn_clock(self):
        """The shared turn clock, made on first use (a body built without __init__, as some tests do, still gets one)."""
        if self._turn_clock_made is None:
            self._turn_clock_made = turn_clock.TurnClock(self._ponder, self._give_up, self._log_wait)
        return self._turn_clock_made

    def _ponder(self, n):
        """The turn clock: Home is slow with its first words. A small thinking motion, never a sound."""
        print(f"turn clock: no first words after {'2' if n == 1 else 'more'} s, a thinking motion ({n})", file=sys.stderr, flush=True)
        self._command("ponder")

    def _give_up(self):
        """The turn clock: 25 s with no sound. The pose relaxes and the robot listens again; an answer that comes later still plays."""
        print("turn clock: no first words after 25 s, relaxing and listening again", file=sys.stderr, flush=True)
        self.listen_pose(False, "no answer from Home for 25 s")

    @staticmethod
    def _log_wait(wait):
        sound = "none" if wait.first_sound_s is None else f"{wait.first_sound_s:.1f} s"
        print(f"turn clock: waited {wait.total_s:.1f} s for Home (first sound {sound}, {wait.thought} thinking motions, "
              f"{'gave up' if wait.gave_up else 'answered'})", file=sys.stderr, flush=True)

    def tick_turn_clock(self):
        self.turn_clock.tick()

    speech_polls = 0            # speech polls in a row, for bringing the listening signs back
    pose_up = False             # the listening signs are showing, as far as the client knows (the body reports its own end)
    played = None               # set by the session: True once the reply's sound has left the speaker
    _pose_due = None            # why the pose is owed, while the robot is still saying its answer

    def pose_when_played(self):
        """Home says `listening` once it has sent the whole reply, which can be seconds before the robot has said it. The
        listening signs wait for the last word: a pose and a chime over its own voice are not a sign of listening."""
        why = self._pose_due
        if why is None:
            return
        try:
            done = self.played is None or bool(self.played())
        except Exception:
            done = True
        if done:
            self._pose_due = None
            self.listen_pose(True, why)

    def session_opened(self, woke):
        """A Home session has opened. Home starts every session in "listening" and reports a state only when it changes,
        so nobody says so: without this the client did not know Home was listening until the first answered line, and
        speech raised no signs (robot, 2027-01-01). A quiet soft-word check shows nothing until Home takes the words up."""
        self.home_listening = woke != "soft_word"
        self.speech_polls = 0
        self.floor_known, self.floor_open, self.floor_s = False, False, None

    def pose_lost(self, why):
        """The body helper ended or was replaced: its pose went with it, so the kit's cyan goes too. Told once."""
        if self.pose_up:
            self.pose_up = False
            emit(f"POSE off {why}")

    def listen_pose(self, on, why):
        """The one place the robot starts or stops showing that it listens. The body gets the pose, and the kit gets a POSE
        line, which turns the eyes cyan and plays the chime. Nothing else starts any of the three (owner, 2026-12-31: they
        ran on three separate rules and never came together). The body ends a pose by itself when nobody speaks."""
        if not self.proc or self.proc.poll() is not None:
            return
        self.pose_up = bool(on)
        hold = self.floor_s if on and self.floor_known and self.floor_open else None
        if hold:
            self._command("listen_on", why, hold)
        else:
            self._command("listen_on" if on else "listen_off", why)
        emit(f"POSE {'on' if on else 'off'} {why}")

    floor_known = False         # Home sent a floor message in this session: the signs follow it and nothing else
    floor_open = False
    floor_s = None

    def floor(self, is_open, seconds, reason):
        """Home's floor changed (owner design, 2027-01-02). Open: Home answers every line for `seconds` more, so the signs
        show, once the robot's own answer has played. Closed: the signs go, and the person says the name again."""
        self.floor_known, self.floor_open, self.floor_s = True, bool(is_open), seconds
        if is_open:
            self._pose_due = f"Home's floor is open for {seconds:g} s" if seconds else "Home's floor is open"
            if self.home_listening:
                self.pose_when_played()
        else:
            self._pose_due = None
            if self.pose_up:
                self.listen_pose(False, f"Home's floor closed ({reason or 'closed'})")

    def floor_allows_speech_signs(self):
        """Speech in the room raises the signs only for a Home that sends no floor message (older than the floor)."""
        return not self.floor_known

    def _enqueue(self, line):
        """Queue one JSON line for the writer thread, dropping the oldest audio line when the queue is full."""
        try:
            self.lines.put_nowait(line)
            return
        except queue.Full:
            pass
        waiting = list(self.lines.queue)
        for index, old in enumerate(waiting):          # an audio line goes first; a command never does
            if '"command":"audio"' in old:
                del self.lines.queue[index]
                break
        else:
            try:
                self.lines.get_nowait()
            except queue.Empty:
                pass
        try:
            self.lines.put_nowait(line)
        except queue.Full:
            pass

    def _command(self, value, why=None, hold_s=None):
        if not self.proc or self.proc.poll() is not None:
            return
        item = {"command": value} if why is None else {"command": value, "why": why}
        if hold_s:
            item["hold_s"] = hold_s
        self._enqueue(json.dumps(item) + "\n")

    def audio(self, chunk, play_at_ns):
        """Offer PCM to the body helper without waiting for motion or its queue."""
        if not self.proc or self.proc.poll() is not None:
            return
        payload = {"command": "audio", "play_at_ns": play_at_ns,
                   "pcm": chunk.astype("<i2", copy=False).tobytes().hex()}
        self._enqueue(json.dumps(payload, separators=(",", ":")) + "\n")

    def turn_early(self, now):
        """Turn while the person is still talking, once about a second of readings agree."""
        if self.turned and self.last_target is not None and now - self.last_target[0] >= TURN_REARM_S:
            self.turned = False         # speech that never went quiet long enough for a new onset still counts as new after a while
        if self.turned:
            self._why_not("already turned during this speech")
            return
        fresh = [t for when, t in self.turn_samples if now - when <= TURN_READING_AGE_S]
        if len(fresh) < EARLY_TURN_SAMPLES:
            return
        target = stable_target(self.turn_samples, now, max_age=TURN_READING_AGE_S)
        if target is None:
            self._why_not(f"readings disagree ({min(fresh):.0f} to {max(fresh):.0f} degrees, no clear majority)")
            return
        clear = self.is_clear(target, now)
        target = self.vet_voice_turn(target, now, clear)
        if target is None or not self.turn_allowed(target, now, fresh):
            return
        self.turned = True
        self._why = None
        self.send_turn(target, now, clear)

    def follows_head(self, now):
        """True when the last two turns were the same way by about the same offset: the reading moves with the head."""
        recent = [offset for when, offset in self.turn_log if now - when <= FOLLOW_WINDOW_S]
        return len(recent) >= 2 and (recent[-1] > 0) == (recent[-2] > 0) and abs(recent[-1] - recent[-2]) <= FOLLOW_SIMILAR_DEG

    def vet_voice_turn(self, target, now, clear):
        """The target a voice reading may turn the head to, or None.

        A voice already within IN_FRONT_DEG of the heading is in front enough. A reading that has twice drawn the same
        turn by the same offset follows the head (its own motors, fan or echo): ignored for FOLLOW_IGNORE_S. A voice
        alone never takes the head past VOICE_ONLY_MAX_DEG; only a clear speaker (five agreeing readings) may."""
        if now < self.ignore_until:
            self._why_not("ignoring, reading follows the head")
            return None
        if self.follows_head(now):
            self.ignore_until = now + FOLLOW_IGNORE_S
            print("turn: ignoring, reading follows the head", file=sys.stderr, flush=True)
            return None
        if abs(target) > VOICE_ONLY_MAX_DEG and not clear:
            if self.head_deg is not None and abs(self.head_deg) >= VOICE_ONLY_MAX_DEG and (self.head_deg > 0) == (target > 0):
                self._why_not("a voice alone does not turn the head further round")
                return None
            target = math.copysign(VOICE_ONLY_MAX_DEG, target)
        if self.head_deg is not None and abs(target - self.head_deg) <= IN_FRONT_DEG:
            self._why_not(f"the voice is already in front ({target - self.head_deg:.0f} degrees off the heading)")
            return None
        return target

    def turn_allowed(self, target, now, fresh):
        """The two rules that keep the head from scattering: a gap between any two turns, and no quick turn back.

        A turn back toward where the head just came from (the opposite way to the last turn) inside REVERSE_WINDOW_S
        needs a target more than REVERSE_MIN_DEG away and REVERSE_READINGS fresh readings that agree."""
        if self.last_target is None:
            return True
        when, last = self.last_target
        if now - when < MIN_TURN_GAP_S:
            self._why_not(f"the last turn was {now - when:.1f} s ago")
            return False
        if self.prev_target is not None and now - when < REVERSE_WINDOW_S:
            before = last - self.prev_target
            step = target - last
            if before and step and (before > 0) != (step > 0):
                agree = [t for t in fresh if abs(t - target) <= TURN_TOLERANCE_DEG]
                if abs(step) <= REVERSE_MIN_DEG or len(agree) < REVERSE_READINGS:
                    self._why_not("a turn back needs a far target and five agreeing readings")
                    return False
        return True

    def _why_not(self, reason):
        """Say once why the head did not turn, so a silent log never has to be guessed at."""
        if reason != self._why:
            self._why = reason
            print(f"turn: not yet, {reason}", file=sys.stderr, flush=True)

    def turn_to_speaker(self, now):
        """"Turn to me": use what is being heard now, or the last place a voice was followed to."""
        target = stable_target(self.turn_samples, now)
        if target is None and self.last_target is not None and now - self.last_target[0] <= LAST_TARGET_S:
            target = self.last_target[1]
        if target is None:
            print("turn: asked, but no voice direction yet", file=sys.stderr, flush=True)
            return
        self.send_turn(target, now)

    def is_clear(self, target, now):
        """True when CLEAR_READINGS or more readings in the window agree with target: someone is clearly speaking from there."""
        agree = [t for when, t in self.turn_samples if now - when <= TURN_WINDOW_S and abs(t - target) <= TURN_TOLERANCE_DEG]
        return len(agree) >= REVERSE_READINGS

    def send_turn(self, target, now, clear=False, lock=False):
        self.prev_target = self.head_deg if self.head_deg is not None else (self.last_target[1] if self.last_target else None)
        if self.head_deg is not None:
            self.turn_log = (list(self.turn_log) + [(now, target - self.head_deg)])[-4:]
        self.last_target = (now, target)
        print(f"turn: sending target={target:.1f}" + (" (clear speaker)" if clear else ""), file=sys.stderr, flush=True)
        command = {"command": "turn_to", "yaw": target}
        if clear:
            command["clear"] = True         # the body may switch away from a held face for this speaker
        if lock:
            command["lock"] = True
            self._last_lock_target = target
        self._enqueue(json.dumps(command) + "\n")
        self.turn_samples = []          # the turn used these readings; start fresh next time
        self.turning_until = now + TURN_SETTLE_S

    def turn_to_wake(self, doa, full, now):
        """Face the voice that woke the robot. The daemon still holds that direction just after the wake word."""
        target = head_target_deg(doa, full, mic_active=True)
        if target is not None:
            self.send_turn(target, now, clear=True, lock=True)
        else:
            print("turn: the wake read gave no usable direction", file=sys.stderr, flush=True)

    wake_bearing = None             # degrees to face, handed over with the wake by the agent (wake_bearing.py); used once

    async def face_wake_voice(self):
        """Face the voice that woke the robot: the bearing the agent heard during the wake word, else a read of the direction now.

        The daemon's first answer after a quiet spell is empty (it starts reading on the first request), so an empty answer is
        asked again for up to WAKE_READ_S; no answer by then means no turn."""
        bearing, self.wake_bearing = self.wake_bearing, None
        self._said_bearing = None
        if self.quiet_wake:         # it may be a television: keep the direction and do not move until Home answers
            self._said_bearing = None if bearing is None else max(-TURN_LIMIT_DEG, min(TURN_LIMIT_DEG, bearing))
            return
        if bearing is not None:
            print(f"turn: wake bearing {bearing:.1f} deg, heard while the wake word was said", file=sys.stderr, flush=True)
            self.send_turn(max(-TURN_LIMIT_DEG, min(TURN_LIMIT_DEG, bearing)), time.monotonic(), clear=True, lock=True)
            return
        loop = asyncio.get_running_loop()
        doa = full = None
        until = time.monotonic() + WAKE_READ_S * WAKE_READ_TRIES
        while True:                                 # the daemon is busy lifting the head at the wake: a short read times out
            try:
                doa, full = await asyncio.gather(loop.run_in_executor(None, _get_json, DOA_URL, WAKE_READ_S),
                                                 loop.run_in_executor(None, _get_json, FULL_STATE_URL, WAKE_READ_S))
            except Exception:
                doa = full = None
            if isinstance(doa, dict) and isinstance(full, dict) or time.monotonic() >= until:
                break
            await asyncio.sleep(WAKE_RETRY_S)
        if not isinstance(full, dict):
            print("turn: no direction for the wake word", file=sys.stderr, flush=True)
            return
        print(f"turn: wake read doa={doa}, head yaw={full.get('head_pose', {}).get('yaw')}", file=sys.stderr, flush=True)
        self.turn_to_wake(doa, full, time.monotonic())

    def look_now(self):
        """Ask the body helper for a frame right away, on the same path turn_to takes."""
        if not self.proc or self.proc.poll() is not None:
            return
        self._enqueue(json.dumps({"command": "look_now"}) + "\n")

    def seek(self, yaw=None):
        """Explicitly ask the body to search, optionally starting toward a known voice direction."""
        request = {"command": "scan", "explicit": True}
        if isinstance(yaw, (int, float)) and not isinstance(yaw, bool) and math.isfinite(yaw):
            request["yaw"] = round(max(-TURN_LIMIT_DEG, min(TURN_LIMIT_DEG, float(yaw))), 1)
        return self.command(request)

    def command(self, item):
        """Pass a spoken movement command to the body helper. True when it was sent."""
        if not self.proc or self.proc.poll() is not None:
            return False
        self.turn_samples = []              # readings from before the head moves say nothing now
        self._enqueue(json.dumps(item) + "\n")
        return True

    def sign(self, state):
        """Show (or with None, end) an antenna sign for what the robot is doing. It moves no head, so readings are kept."""
        if self.proc and self.proc.poll() is None:
            self._enqueue(json.dumps({"command": "sign", "state": state}) + "\n")

    def show(self, item):
        """Pass something to show (a mood, a gesture, a dance, a taught move) to the body helper. True when it was sent."""
        return self.command({"command": "show", **item})

    def cue(self, name, bearing_rad, now):
        """Pass a silent body cue from Home to the body helper. True when it was sent."""
        mind_tap.event("do", "cue", "cue received from Home")
        if name not in CUE_NAMES or not self.proc or self.proc.poll() is not None:
            return False
        item = {"command": "cue", "cue": name}
        if isinstance(bearing_rad, (int, float)) and not isinstance(bearing_rad, bool) and math.isfinite(bearing_rad):
            item["bearing_rad"] = float(bearing_rad)
        self._enqueue(json.dumps(item) + "\n")
        self.turn_samples = []          # readings from before the head moved say nothing now
        self.turning_until = now + CUE_SETTLE_S
        return True

    def flush(self):
        self._command("stop")

    def sleep(self):
        self.turn_clock.end()
        self._last_lock_target = None
        self._heard_target = None
        self._said_bearing = None
        if self.proc and self.proc.poll() is None:
            self._command("quit")
            self._enqueue(None)               # the sentinel goes in after "quit"; _enqueue never blocks, even on a full queue
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        self.proc = None
        self.home_listening = False
        self.pose_lost("the body helper stopped")


class Fault(Exception):
    """A session that cannot run; the text says what went wrong and what to do."""


REPLY_GRACE_S = 15.0


class IdleClock:
    """How long it has been since the last word, so a silent session can end itself."""

    def __init__(self, seconds, clock=time.monotonic):
        self.seconds = float(seconds)
        self.clock = clock
        self.last = clock()

    graced = False

    def touch(self):
        self.last = self.clock()
        self.graced = False

    def heard(self):
        """Words were heard. They give the reply REPLY_GRACE_S to start, once per silence, so a late question is answered and a
        television cannot hold the session open."""
        if not self.graced:
            self.graced = True
            self.last = max(self.last, self.clock() - self.seconds + REPLY_GRACE_S)

    def expired(self, speaking=False):
        """True once seconds have passed since the last word. 0 or less never expires."""
        if speaking or self.seconds <= 0:
            return False
        return (self.clock() - self.last) >= self.seconds


CHECK_IN_S = 60             # Home shows a robot offline after 150 s without one
AWAY_CHECK_IN_S = 10        # while Home is gone, so it is noticed soon after it returns
PING_S = 10.0               # a half-open link (no answer to a ping for this long) closes the session, within about 20 s
PLAYOUT_DRAIN_S = 0.12
DOA_POLL_S = 0.2
DAEMON_API = daemon_link.url()
WAKE_READ_S = 1.0                # how long the one wake-time direction read may take
WAKE_READ_TRIES = 2
WAKE_RETRY_S = 0.1               # an empty direction answer is asked again this soon
DOA_URL = DAEMON_API + "/api/state/doa"
FULL_STATE_URL = DAEMON_API + "/api/state/full"


def set_motor_mode(mode, timeout=3.0):
    """Ask the daemon for a motor mode ("enabled" or "gravity_compensation")."""
    request = urllib.request.Request(f"{DAEMON_API}/api/motors/set_mode/{mode}", method="POST")
    with urllib.request.urlopen(request, timeout=timeout):
        pass


def _get_json(url, timeout=0.6):
    """Read one local daemon state endpoint with a short, bounded timeout."""
    return daemon_link.get_json(url, timeout)


LOOK_ONSET_S = 2.0            # speech must be absent this long before a new onset counts


class MicActivity:
    """Says whether the robot's own microphone hears speech right now, without any model: block loudness against a slow quiet floor.

    The daemon's speech_detected flag is sparse and late on the robot, so a direction reading also counts while this is active.
    """

    def __init__(self):
        self.floor = None
        self.loud_at = None
        self.run_from = None            # when the current unbroken run of loud blocks began
        self.run_peak = 0.0             # the loudest block of this run, in block loudness (16-bit units)
        self.run_floor = 0.0            # the quiet floor when this run began
        self.run_peak_at = 0.0          # when the loudest block came
        self.run_reported = True        # the run's impulse verdict was taken (True while no run waits for one)

    def update(self, block, now):
        samples = np.asarray(block).astype("float32")
        rms = float(np.sqrt(np.mean(samples * samples))) if samples.size else 0.0
        if self.floor is None or rms < self.floor:
            self.floor = rms
        else:
            self.floor += (rms - self.floor) * 0.002        # the floor creeps up slowly, so speech never becomes the floor
        if rms >= max(MIC_MIN_RMS, self.floor * MIC_FLOOR_MULTIPLE):
            if self.loud_at is None or now - self.loud_at > MIC_HANGOVER_S:
                self.run_from = now
                self.run_peak, self.run_floor, self.run_reported = 0.0, max(self.floor, 1.0), False
            if rms > self.run_peak:
                self.run_peak, self.run_peak_at = rms, now
            self.loud_at = now

    def active(self, now):
        return self.loud_at is not None and now - self.loud_at <= MIC_HANGOVER_S

    def take_burst(self, now):
        """Once per loud run, after it ends: what it was (peak, floor, rise to the peak, length), whether it was a sudden sound, and why not.

        Sudden: short (under IMPULSE_MAX_S, so never speech), far above the quiet floor and loud in itself. A hum, a TV and talking are not."""
        if self.run_reported or self.loud_at is None or now - self.loud_at <= MIC_HANGOVER_S:
            return None
        self.run_reported = True
        length = self.loud_at - self.run_from
        why = ("" if length <= IMPULSE_MAX_S else f"longer than {IMPULSE_MAX_S:g} s (talk or a machine)")
        if not why and self.run_peak < IMPULSE_MIN_RMS:
            why = f"too quiet (under {IMPULSE_MIN_RMS:g})"
        if not why and self.run_peak < self.run_floor * IMPULSE_FLOOR_MULTIPLE:
            why = f"not far enough above the quiet floor ({IMPULSE_FLOOR_MULTIPLE:g} times)"
        return {"peak": self.run_peak, "floor": self.run_floor, "rise_s": max(0.0, self.run_peak_at - self.run_from),
                "length_s": length, "impulse": not why, "why": why}

    def take_impulse(self, now):
        """True once, after a loud run has ended, when that run was a sudden sound."""
        burst = self.take_burst(now)
        return bool(burst and burst["impulse"])

    def speech_like(self, now):
        """Loud for at least MIC_SPEECH_MIN_S without a break: long enough to be a person talking rather than a bark, a door or a clap."""
        return self.active(now) and self.run_from is not None and self.loud_at - self.run_from >= MIC_SPEECH_MIN_S


class SpeechOnset:
    """Reports the moment someone starts speaking, after a stretch without speech.

    Pure state: hand it whether the daemon heard speech and when, and it answers True exactly
    once per onset. Continuous speech reports once; a gap of quiet_s or more starts a new one.
    """

    def __init__(self, quiet_s=LOOK_ONSET_S):
        self.quiet_s = float(quiet_s)
        self.last_speech_at = None      # when speech was last reported, or None before the first word

    def update(self, detected, now):
        """True when speech appears now after at least quiet_s without it."""
        if not detected:
            return False
        onset = self.last_speech_at is None or now - self.last_speech_at >= self.quiet_s
        self.last_speech_at = now
        return onset


MIC_MIN_RMS = 250.0           # a block quieter than this is never speech (16-bit units; the room's hum on the robot is far below)
MIC_FLOOR_MULTIPLE = 4.0      # speech is this many times the quiet floor
MIC_SPEECH_MIN_S = 1.0        # loudness alone turns the head only after a run this long: a bark, a door or a clap is shorter (2026-12-18, gate G02)
IMPULSE_MAX_S = 0.8           # a sudden sound is a burst this short or shorter; a longer run is talk or a machine (2026-12-25)
IMPULSE_MIN_RMS = 1500.0      # and loud in itself (16-bit units), so a word said quietly is not one
IMPULSE_FLOOR_MULTIPLE = 20.0  # and this many times the quiet floor (unmeasured on the robot; talk reads far lower)
MIC_HANGOVER_S = 0.4          # a loud block counts as speech for this long, so the gaps between words do not drop it
HEARING_EVERY_S = 0.4          # how often the body is told speech is still coming in
HEARING_POLLS = 3              # this many in a row before it counts as someone talking
TURN_READING_AGE_S = 1.0      # an early turn uses only readings this fresh
SOUND_DIRECTION_S = 3.0        # a sound without a bearing of its own uses a direction reading this fresh
TURN_WINDOW_S = 4.0           # direction readings older than this do not count toward a turn
TURN_TOLERANCE_DEG = 30       # a stable person's DoA can spread this far while they talk; wider disagreement is still rejected
LAST_TARGET_S = 20.0          # "turn to me" may reuse a direction this old
EARLY_TURN_SAMPLES = 3        # this many fresh agreeing readings (0.2 s apart) before turning mid-sentence
TURN_REARM_S = 5.0            # keep following one speaker after a short settle, but still require fresh agreeing readings
SCAN_GAP_S = 30.0             # at most one look-for-the-speaker request per this long (Home's "thinking" means the speech was addressed to the robot)
FREE_SPEED_DEG_S = 30.0         # no spoken move is faster than this
LOOK_YAW_MAX_DEG, LOOK_PITCH_MAX_DEG = 60.0, 30.0     # a spoken look is small
IN_FRONT_DEG = 20.0            # a voice this close to the heading is in front enough: no turn
FOLLOW_SIMILAR_DEG = 8.0      # two turns this alike in offset, same way: the reading follows the head
FOLLOW_WINDOW_S = 120.0       # ... when both happened within this long
FOLLOW_IGNORE_S = 30.0        # and the voice is ignored this long
VOICE_ONLY_MAX_DEG = 90.0     # a voice reading alone never takes the head past this; a clear speaker may
ANTENNA_MOVING_RAD_S = 0.3    # antennas faster than this are a move (the idle sway peaks near 0.13, a commanded move near 1)
HEAD_MOVING_DEG = 1.0         # head or body faster than this per direction poll is a move: its motors are noise
BURST_LOG_GAP_S = 2.0         # at most one burst line this often, so a noisy room cannot flood the log
SOUND_REFLEX_GAP_S = 6.0      # one antenna perk at a noise, then no other for this long
NOISE_SETTLE_S = 1.5          # direction readings ignored this long while the antennas perk
SOUND_ANGLE_LEAD_S = 0.3      # a new angle reading counts for a sound that began up to this long after it
OWN_NOISE_TAIL_S = 0.5        # readings stay ignored this long after the robot's own noise stops
MIN_TURN_GAP_S = 4.0          # no two turns closer than this
THINKING_TURN_GAP_S = 6.0     # the thinking turn is skipped when the head turned this recently
REVERSE_WINDOW_S = 30.0       # a turn the other way inside this window must clear the next two limits
REVERSE_MIN_DEG = 60.0
REVERSE_READINGS = 5
TURN_SETTLE_S = 1.5           # ignore readings this long after a turn starts
CUE_NAMES = ("notice", "offer", "relax", "go_on")     # go_on: a silent nod at an unfinished pause
CUE_SETTLE_S = 4.0            # direction readings taken while a cue moves the head are motor noise
TURN_LIMIT_DEG = motion_gate.YAW_LIMIT_DEG   # body plus head reach about 225 degrees; a head angle wraps past 180, less the margin


RAIL_MARGIN_RAD = math.radians(3)  # an angle this close to either end of the sensor's 0 to pi range is the end stop, not a voice
STUCK_ANGLE_S = 8.0                # the same angle for this long is a held value (design-lessons.md)

TRACE_MAX_BYTES = 4_000_000
FACE_URL = DAEMON_API + daemon_link.FACE_ROUTE
EVIDENCE_HALF_VIEW_DEG = 30.0      # the camera is taken to cover a voice this close to where the head points (the lens sees about 51 each way)
EVIDENCE_TAN_HALF_FOV = math.tan(math.radians(CAMERA_HFOV_DEG / 2))  # the one measured camera width
EVIDENCE_FACE_KEEP_S = 1.5         # a face seen this recently still counts, with its age


def trace_turn(path, doa, full, playing):
    """One row of what the head is doing: angles only, never audio or words. Off unless AGENT_TURN_TRACE is set."""
    try:
        mind_tap.event("sense", "heard_sound", lambda: "direction sampled; " + ("speech" if doa.get("speech_detected") else "not speech"), reason="sound direction changed")
        if os.path.exists(path) and os.path.getsize(path) > TRACE_MAX_BYTES:
            os.replace(path, path + ".1")
        try:
            face = daemon_link.read_face(_get_json)
        except Exception:
            face = {}
        row = {"t": round(time.time(), 2), "angle": doa.get("angle"), "speech": doa.get("speech_detected"),
               "head_yaw": full.get("head_pose", {}).get("yaw"), "body_yaw": full.get("body_yaw"),
               "face": face.get("detected"), "face_x": face.get("x"), "playing": playing}
        with open(path, "a") as out:
            out.write(json.dumps(row) + "\n")
    except Exception:
        pass                                   # a diagnostic must never affect the conversation


def head_target_deg(doa, full, mic_active=False):
    """Where the head should point, in degrees, or None when no one is speaking or data is missing.

    Speech counts when the daemon says so or the kit's own microphone is loud (mic_active); the angle comes from the daemon either way."""
    if not isinstance(doa, dict) or not isinstance(full, dict) or not (doa.get("speech_detected") or mic_active):
        return None
    pose = full.get("head_pose", {})
    try:
        angle = float(doa["angle"])
        yaw = float(pose["yaw"])
    except (KeyError, TypeError, ValueError):
        return None
    if on_rail(angle):
        return None
    target = math.degrees(yaw + (math.pi / 2 - angle))
    return max(-TURN_LIMIT_DEG, min(TURN_LIMIT_DEG, target))


def _angles(full, key):
    """The joint angles (radians) a daemon state gives under key, or None when it gives none that can be used."""
    try:
        values = tuple(float(value) for value in full[key])
    except (KeyError, TypeError, ValueError):
        return None
    return values if values and all(math.isfinite(value) for value in values) else None


def on_rail(angle):
    """True for a reading at either end of the direction sensor's range."""
    return min(abs(angle), abs(angle - math.pi)) <= RAIL_MARGIN_RAD


def stable_target(samples, now, max_age=None):
    """The direction the freshest readings mostly agree on, or None when no direction clearly wins.

    samples are (monotonic time, target degrees). Readings within TURN_TOLERANCE_DEG of each other form a group.
    The largest group wins when it has at least two readings and more than all the others together, and its median
    is the answer. Readings that fall in two groups (the speaker and a reflection) give the bigger group; a tie gives None.
    """
    fresh = [target for when, target in samples if now - when <= (max_age or TURN_WINDOW_S)]
    if len(fresh) < 2:
        return None
    best = []
    for center in fresh:
        group = [t for t in fresh if abs(t - center) <= TURN_TOLERANCE_DEG]
        if len(group) > len(best):
            best = group
    if len(best) < 2 or len(best) <= len(fresh) - len(best):
        return None
    return float(np.median(np.array(best, dtype="float64")))


def room_direction(doa, full):
    """Return the room-frame speech direction, or None when state is incomplete."""
    if not isinstance(doa, dict) or not isinstance(full, dict) or not doa.get("speech_detected"):
        return None
    pose = full.get("head_pose", {})
    try:
        angle = float(doa["angle"])
        yaw = float(pose["yaw"])
    except (KeyError, TypeError, ValueError):
        return None
    return None if on_rail(angle) else angle - yaw


class SourceEvidence:
    """What the robot saw at one moment of speech, in the source_evidence v1 shape Home reads, plus head_yaw_deg and looked."""

    def __init__(self, mic_array=None):
        self.mic_array = mic_array  # this robot's microphone array readings (mic_array.MicArray), or None
        self.hub_v2 = False         # the hub said it accepts version 2 on this connection; until then every sample is version 1
        self.hub_room = False       # the hub asked for the room numbers and this robot can give them
        self.finder_works = False   # the daemon's face finder has reported a face this session, so an empty picture means something
        self.last_face = None       # (monotonic time, bearing in degrees) of the last face seen
        self.live = head_control.LiveFace()

    def hub_says(self, kind, payload):
        """Home's session_start lists what it accepts. A newer robot must never make an older hub drop its turns, so version 2 waits for it."""
        if kind == "session_start":
            accepts = payload.get("accepts") if isinstance(payload, dict) else None
            self.hub_v2 = isinstance(accepts, (list, tuple)) and "source_evidence_v2" in accepts
            self.hub_room = (isinstance(accepts, (list, tuple)) and "source_evidence_room" in accepts
                             and "room_talk" in identity.declared_capabilities())

    def sample(self, doa, full, face, now, settled, t_ns=None, self_voice=False, loudspeaker=False, room=None):
        if not isinstance(doa, dict) or not isinstance(full, dict) or not doa.get("speech_detected"):
            return None
        try:
            angle = float(doa["angle"])
            yaw = float(full["head_pose"]["yaw"])
        except (KeyError, TypeError, ValueError):
            return None
        wrap = lambda deg: (deg + 180) % 360 - 180
        head = wrap(math.degrees(yaw))
        voice = wrap(head + 90 - math.degrees(angle))
        if isinstance(face, dict) and face.get("detected") is True and self.live.reading((face.get("x"), face.get("y")), now) is not None:
            self.finder_works = True
            try:
                bearing = wrap(head + math.degrees(math.atan(-float(face["x"]) * EVIDENCE_TAN_HALF_FOV)))
                self.last_face = (now, bearing)
            except (KeyError, TypeError, ValueError):
                pass                       # a bad x is treated as no face
        faces = None
        if face is not None:
            faces = []
            if self.last_face is not None and now - self.last_face[0] <= EVIDENCE_FACE_KEEP_S:
                seen_at, bearing = self.last_face
                faces = [(bearing, (now - seen_at) * 1000)]
        looked = (self.finder_works and settled and face is not None
                  and abs(wrap(voice - head)) <= EVIDENCE_HALF_VIEW_DEG)
        return source_feed.source_sample(voice_deg=voice, head_deg=head, faces=faces, looked=looked,
                                         t_ns=time.time_ns() if t_ns is None else t_ns,
                                         self_voice=self_voice, loudspeaker=loudspeaker,
                                         mic_array=self.mic_array if self.hub_v2 else None,
                                         room=room if self.hub_room else None)


def wake_room(word):
    """The room numbers from the kit's "room={...}" wake word, or None. Never printed or written down."""
    try:
        got = json.loads(word[len("room="):])
    except ValueError:
        return None
    return got if isinstance(got, dict) else None


def forward_hearing_help(voice=None):
    """The shared socket hands Home's hearing_help to commons presence/room_talk_view in this process. Pass it on to the
    service, which holds what the dashboard reads. When Home says listening all the time is off, ``voice`` stops sending the
    room numbers until a later session_start asks again."""
    said = room_talk_view.hub_said

    def hub_said(on, reason):
        said(on, reason)
        emit(f"HEARINGHELP {'on' if on else 'off'} {reason if re.fullmatch('[a-z_]{1,32}', reason) else ''}".strip())
        if voice is not None and not on and reason in room_file.OFF_REASONS:
            voice.stop_room()

    room_talk_view.hub_said = hub_said


def mic_array_seam():
    """This robot's microphone array reader, built only when the capability is declared (an optional feature that is off is not imported)."""
    if "mic_array" not in identity.declared_capabilities():
        return None
    import mic_array
    return mic_array.MicArray()


class AudioCount:
    """How much microphone sound went to Home, told once a minute. On 2027-01-02 Home heard no speech for six minutes on an
    open session and nothing on the robot could say whether it had sent sound or silence."""

    def __init__(self, now):
        self.since, self.blocks, self.silenced = now, 0, 0

    def block(self, silenced, now):
        self.blocks += 1
        self.silenced += bool(silenced)
        if now - self.since < 60.0:
            return None
        line = (f"audio to Home: {self.blocks} blocks in {now - self.since:.0f} s, "
                f"{self.silenced} sent as silence (the robot's own voice guard)")
        self.since, self.blocks, self.silenced = now, 0, 0
        return line


def quiet_wait_holder():
    """A HomeVoice with nothing opened, for tests of the quiet wake's wait."""
    return object.__new__(HomeVoice)


def wake_shows_listening(woke, retry):
    """Whether opening the microphone shows the listening signs. A person woke the robot, or Home came back to a robot that
    was awake without it: the kit sends no wake reason for a wake while Home is away, so a retry counts (robot, 2027-01-01)."""
    return woke in ("wake_word", "antenna", "stare") or (retry and woke != "soft_word")


def wake_hello(woke, wake_deg):
    """The wake part of the hello: who woke the robot and, for a wake word, where it was said.

    `wake_deg` is the room bearing the agent heard during the word (left is positive). Home compares it with the direction of each
    line, so it is sent in that frame: the chip's angle less the head's turn, which is 90 degrees less the bearing."""
    if not woke:
        return None
    hello = {"woke": woke}
    if woke == "wake_word" and wake_deg is not None:
        hello["wake_rad"] = wake_rad(wake_deg)
    return hello


def wake_rad(wake_deg):
    """The bearing of the wake word in the frame of a `direction` message: 90 degrees less the bearing, in radians."""
    return math.radians((90.0 - float(wake_deg)) % 360.0)


def idle_seconds():
    """Quiet seconds that end a Home session: AGENT_HOME_IDLE_S when set, else AGENT_AUTO_SLEEP_MIN minutes.

    Zero or less means the session never ends on its own; only a wake of sleep does.
    """
    value = os.environ.get("AGENT_HOME_IDLE_S", "").strip()
    if not value:
        minutes = os.environ.get("AGENT_AUTO_SLEEP_MIN", "").strip() or "10"
        value = str(float(minutes) * 60)
    return float(value)


class ClipCapture(source_feed.ClipCapture):
    """The shared clip-on-request (commons presence/source_feed) with this robot's microphone block length."""

    def __init__(self, post, on_sign=lambda state: None):
        self.on_sign = on_sign            # "recording" while a clip is being taken, None once it is over
        super().__init__(post, block_ms=BLOCK_MS)

    def ask(self, payload):
        asked = super().ask(payload)
        if asked:
            self.on_sign("recording")
        return asked

    def reset_request(self):
        super().reset_request()
        self.on_sign(None)


class HomeVoice:
    evidence_on = False     # set per conversation: AGENT_HOME_EVIDENCE=1, or Home's send_evidence command
    evidence = None

    @functools.cached_property
    def shows(self):
        return home_shows.HomeShows(
            lambda: self.body, lambda line: emit(f"SAY {line}"), emit,
            lambda: _get_json(FULL_STATE_URL + "?with_antenna_positions=true"), set_motor_mode)

    def __init__(self):
        self.base = (os.environ.get("AGENT_HOME_URL", "").strip()).rstrip("/")
        self.ports = home_ports.HomePorts(self.base) if self.base else None
        self.voice_base = self.ports.base_for_known("voice") if self.ports else ""
        self.url_override = os.environ.get("AGENT_HOME_WS_URL", "").strip()   # a fixed socket address (tests, bench rigs) wins over the leased voice port
        self.url = self.url_override or (ws_url(self.voice_base) if self.voice_base else "")
        self.capture_cmd = shlex.split(os.environ.get("AGENT_HOME_CAPTURE", "").strip() or CAPTURE)
        self.playback_cmd = shlex.split(os.environ.get("AGENT_HOME_PLAYBACK", "").strip() or PLAYBACK)
        self.cookie = None
        self.signing = threading.Lock()
        self.body = BodyFeatures(enabled=os.environ.get("AGENT_HOME_BODY", "0") == "1")
        self.idle_seconds = idle_seconds()
        self.sleep_reason = ""          # empty when sleep was asked for, "quiet" when the idle clock ended it
        self.sleep_requested = asyncio.Event()
        self.engagement = None          # commons presence/soft_word.Engagement while a soft wake waits for Home to take it up
        self.session_running = False      # awake while a conversation runs, asleep between them
        self.clip = ClipCapture(lambda request_id, pcm: threading.Thread(
            target=self._post_clip, args=(request_id, pcm), daemon=True).start(), lambda state: self._sign(state))
        self.evidence_on = os.environ.get("AGENT_HOME_EVIDENCE", "0").strip() == "1"
        self.evidence = SourceEvidence(mic_array_seam())

    def paired(self):
        try:
            home_pair.read_token()
            return True
        except RuntimeError:
            return False

    def sign_in(self):
        """Trade the saved device token for a session cookie (blocking; kept for later wakes)."""
        if not self.base:
            raise Fault("AGENT_HOME_URL is not set; put Home's address in ~/maipai-agent/agent.env "
                        "(AGENT_HOME_URL=http://192.0.2.20:8787) and restart the kit")
        with self.signing:
            if self.cookie:             # the warm-up at start already did it
                return self.cookie
            try:
                token = home_pair.read_token()
            except RuntimeError:
                raise Fault(f"this robot is not paired with MaiPai Home; {PAIR_HINT}") from None
            try:
                self.cookie = home_pair.session_cookie(self.base, token)
            except RuntimeError as exc:
                raise Fault(f"{exc}. If Home no longer knows this robot, {PAIR_HINT}") from None
            return self.cookie

    def check_in(self):
        """Tell Home this robot is on (blocking). Home calls it offline otherwise."""
        payload = {"online": True, "last_seen": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "activity": "awake" if self.session_running else "asleep",
                   "board": BOARD}
        mood = checkin_mood()
        if mood:
            payload["mood"] = mood
        dashboard = dashboard_link.read()
        if dashboard is not None:
            payload["dashboard_url"] = dashboard      # "" tells Home the dashboard was stopped
        ip = local_ip(self.base)
        if ip:
            payload["ip"] = ip
        rssi = signal_level(interface=os.environ.get("AGENT_HOME_WLAN", WLAN),
                            path=os.environ.get("AGENT_HOME_WIRELESS", WIRELESS))
        if rssi is not None:
            payload["rssi"] = rssi
        try:
            signed_request(self, self.ports.base_for("control"), "/api/devices/me/checkin", data=json.dumps(payload).encode(),
                           method="PUT", content_type="application/json", timeout=8, context=home_pair.ssl_context())
        except urllib.error.HTTPError as exc:
            raise Fault(f"Home refused the check-in ({exc.code}); {PAIR_HINT}") from None
        except OSError as exc:
            raise Fault(f"could not reach MaiPai Home at {self.base} ({exc}); check that Home is on") from None

    def check_in_soon(self):
        """Report both ends of a session right away, so the page moves without waiting for the beat."""
        threading.Thread(target=self._check_in_quietly, daemon=True).start()

    def _check_in_quietly(self):
        try:
            self.check_in()
        except Exception:
            pass                      # the minute-long beat reports the same fault again

    def _get_asset(self, path):
        """One file from Home with this robot's sign-in (blocking)."""
        target = self.ports.base_for(home_ports.role_for("GET", path))
        return signed_request(self, target, path, timeout=20, context=home_pair.ssl_context())[1]

    def _sign(self, state):
        body = getattr(self, "body", None)      # the clip is made before the body in a new HomeVoice
        if body is not None:
            body.sign(state)

    def _post_clip(self, request_id, pcm):
        """Send one asked-for clip to Home (blocking). A failure is said in the log and the clip is gone."""
        target = self.ports.base_for("voice")
        path = f"/api/music/identify?kind=pcm16&rate={RATE}&request={request_id}"
        try:
            signed_request(self, target, path, data=pcm, method="POST", content_type="application/octet-stream",
                           timeout=20, context=home_pair.ssl_context())
        except Exception as exc:          # the ask times out in Home; the next one tries again
            print(f"could not send Home the clip it asked for ({type(exc).__name__}); check that Home is on", file=sys.stderr, flush=True)

    def sync_clips(self):
        """Fetch the lines Home recorded in the companion's voice when they changed (blocking). Never raises."""
        try:
            return home_clips.sync(self._get_asset, os.path.join(HERE, "clips"), os.path.join(HERE, "home-clips"))
        except Exception as exc:
            return f"failed: {type(exc).__name__}: {exc}"

    def live_line(self, event):
        """Ask Home for a line recorded for one moment of being handled (blocking). Returns the file it wrote, or "".

        It waits at most a second, so nothing here signs in: without a session cookie there is no line this time."""
        if not self.base or not self.cookie:
            return ""
        try:
            body = json.dumps({"event": event}).encode()
            target = self.ports.base_for("control")
            request = urllib.request.Request(f"{target}/api/devices/me/handling", data=body, method="POST",
                                             headers={"Content-Type": "application/json", "Origin": target, "Cookie": self.cookie})
            with urllib.request.urlopen(request, timeout=1.0, context=home_pair.ssl_context()) as response:
                data = b"" if response.status != 200 else response.read()
            if not data:
                return ""
            os.makedirs(LINE_DIR, exist_ok=True)
            final = os.path.join(LINE_DIR, f"move-{event}-live.wav")
            staging = f"{final}.{os.getpid()}.part"
            with open(staging, "wb") as f:
                f.write(data)
            os.replace(staging, final)          # whole or not at all: the kit reads it the moment it is named
            return final
        except Exception:
            return ""

    overheard = None      # (meta, pcm) said just before a look woke the robot; sent once, before the live microphone

    async def send_overheard(self, socket):
        """The clip of what was said just before the look, then its audio in the microphone's own block size."""
        clip, self.overheard = self.overheard, None
        if clip:
            meta, pcm = clip
            clip = OverheardClip(int(meta["started_ms_ago"]), int(meta["ended_ms_ago"]), pcm)
        await send_overheard(socket, clip, rate=RATE, block_bytes=FRAMES * 2)

    def duplex_client(self):
        """The shared two-way voice client, wired to this robot's leased ports, sign-in and household certificate."""
        def sign_in():
            self.sign_in()
            return self.cookie

        def refresh():
            if self.ports.leased:
                return asyncio.get_running_loop().run_in_executor(None, self.ports.refresh)

        def base_source():
            self.voice_base = self.ports.base_for("voice")
            self.url = self.url_override or ws_url(self.voice_base)
            return self.voice_base

        client = DuplexClient(self.base, sign_in, endpoint=ENDPOINT, device=device_name(), url=self.url_override,
                              ssl_context=home_pair.ssl_context(), base_source=base_source, on_unreachable=refresh,
                              off_hint="turn it on in Home's voice settings, then say Hey Reachy again")
        client.cookie = self.cookie
        return client

    woke = None              # who woke it for this session, told to Home in the hello
    wake_deg = None          # where the wake word was said (room bearing, degrees), told to Home in the hello
    trace_id = None          # ROBOT-TRACE-01: the turn Home is tracing, None while its switch is off
    reply_trace = None       # the traced reply now playing
    reply_started = False
    reply_all_sent = False
    reply_open = False         # a reply's audio is arriving: set at its start, cleared when Home says it sent it all
    said = None                # a line the robot said by itself just before this session, told to Home in the hello
    said_at = 0.0              # when it was said (time.monotonic)
    live_client = None         # the duplex client of the open session, for a line said during it
    room = None                # this conversation's room numbers, from the wake word; memory only, dropped when it ends
    room_told = None           # what the kit was last told the hub wants
    connect_first = False    # a retry while Home is away: the microphone stays with the wake listener until Home has answered
    mic_released = None      # set by the kit's "mic" line, once the wake listener has let the microphone go

    def stop_room(self):
        """Home no longer asks for room numbers: nothing of them is held or sent."""
        self.room, self.room_told = None, False
        if self.evidence is not None:
            self.evidence.hub_room = False

    def hub_says(self, kind, payload):
        """What Home lists in session_start, and the kit told when Home starts or stops asking for room numbers."""
        if kind != "session_start" or self.evidence is None:
            return
        self.evidence.hub_says(kind, payload)
        if self.evidence.hub_room != bool(self.room_told):
            self.room_told = self.evidence.hub_room
            emit("ROOMTALK on" if self.room_told else "ROOMTALK off")

    async def session(self, woke_at):
        """One conversation: from the wake until sleep, a fault, or Home closing the socket."""
        capture = playback = socket = None
        tasks = []
        self.evidence_on = os.environ.get("AGENT_HOME_EVIDENCE", "0").strip() == "1"
        self.evidence = SourceEvidence(mic_array_seam())
        self.clip.reset()
        self.trace_id = self.reply_trace = None
        emit("TRACE idle")
        player = Player(buffered="playout_buffer" in HELLO_CAPABILITIES)   # hold a little reply audio so a late block is not heard
        self.body.played = player.drained       # the listening signs wait until the robot has finished its answer
        stop = threading.Event()
        idle = IdleClock(self.idle_seconds)
        try:
            if not self.base:
                raise Fault("AGENT_HOME_URL is not set; put Home's address in ~/maipai-agent/agent.env "
                            "(AGENT_HOME_URL=http://192.0.2.20:8787) and restart the kit")
            if not self.paired():
                raise Fault(f"this robot is not paired with MaiPai Home; {PAIR_HINT}")
            held = asyncio.Queue()
            listening = asyncio.Event()

            async def open_microphone():
                nonlocal capture
                capture = await asyncio.create_subprocess_exec(*self.capture_cmd, stdout=subprocess.PIPE,
                                                               stderr=subprocess.DEVNULL)
                tasks.insert(0, asyncio.create_task(self._microphone(capture, held, woke_at)))
                listening.set()

            if not self.connect_first:
                await open_microphone()         # a person woke it: listen while Home connects, so the first words are kept
            playback = subprocess.Popen(self.playback_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
            client = self.duplex_client()
            self.live_client = client
            handler = self.reply_handler(client, player, idle)

            async def opened():
                socket = client.socket
                self.cookie = client.cookie or self.cookie
                retry = not listening.is_set()
                if retry:
                    # A retry: Home has answered, so now the kit takes the microphone from the wake listener and says "mic".
                    emit("ANSWERED")
                    try:
                        await asyncio.wait_for(self.mic_released.wait(), MIC_RELEASE_S)
                    except (asyncio.TimeoutError, AttributeError):
                        print(f"the kit did not hand over the microphone within {MIC_RELEASE_S:g} s; opening it anyway",
                              file=sys.stderr, flush=True)
                    await open_microphone()
                await self.send_overheard(socket)
                self.body.start(self.base, self.cookie)
                self.body.session_opened(self.woke)
                if wake_shows_listening(self.woke, retry) and getattr(self.body, "listen_pose", None) is not None:
                    # the microphone is open and Home is hearing it: the listening pose
                    why = f"woke by {self.woke}" if self.woke else "Home is back"
                    self.body.listen_pose(True, f"{why}, Home hears the microphone")
                self.body.quiet_wake = self.woke == "soft_word"
                await self.body.face_wake_voice()
                self.session_running = True
                try:
                    care_mood_unit.DEFAULT.care("talk")        # a conversation counts as care when Home's rule says so
                except Exception:
                    pass
                self.check_in_soon()
                threading.Thread(target=self._play, args=(player, playback, stop, self.body), daemon=True).start()

            async def microphone_ended(_socket):
                await listening.wait()
                await tasks[0]                   # a stopped microphone raises its Fault and ends the session

            async def idle_watch(_socket):
                await self._idle_watch(player, idle)

            async def direction(socket):
                await self._direction(socket, player)

            async def trace_play(socket):
                while True:
                    await self._trace_play(socket, player)
                    await asyncio.sleep(REPORT_S)

            extra = [microphone_ended, idle_watch, direction, trace_play]

            async def watch_woke(socket):
                self.pending_woke = None        # a wake from before this session is in its hello
                while True:
                    await asyncio.sleep(STARE_POLL_S)
                    message, self.pending_woke = self.pending_woke, None
                    if message:
                        await socket.send(json.dumps(message))
                        print(f"{time.strftime('%H:%M:%S')} wake: told Home the wake word was heard in this session"
                              f"{' (with its direction)' if 'wake_rad' in message else ''}", file=sys.stderr, flush=True)

            extra.append(watch_woke)
            if getattr(self.body, "take_stare", None) is not None:
                async def watch_stare(socket):
                    self.body.take_stare()      # a look from before this conversation counts for nothing
                    while True:
                        await asyncio.sleep(STARE_POLL_S)
                        if not self.body.take_stare():
                            continue
                        if not player.drained():
                            print("look: held, not sent to Home (the robot is speaking)", file=sys.stderr, flush=True)
                            continue
                        await send_stare(socket)
                        self.body.listen_pose(True, "a held look")
                        print("look: held, wake sent to Home (woke stare)", file=sys.stderr, flush=True)
                        emit("LOOK")

                extra.append(watch_stare)
            hello = wake_hello(self.woke, self.wake_deg)
            if self.said and time.monotonic() - self.said_at <= reply_listen.SAID_FRESH_S:
                hello = dict(hello or {}, said=self.said)       # only a line said just now: an old one is nothing to answer
            hello = dict(hello or {}, **geometry_hello_for_robot(), capabilities=list(self.shows.capabilities(HELLO_CAPABILITIES)))
            self.said = None
            try:
                outcome = await client.run(held, handler, player, hello=hello, on_open=opened, tasks=extra,
                                           on_first_block=lambda: emit(f"HEARING {round((time.monotonic() - woke_at) * 1000)}"))
            except DuplexFault as exc:
                message = str(exc)
                if message.endswith("check that Home is on"):     # the robot's own settings file is where the address lives
                    message = message[:-len("check that Home is on")] + ("check AGENT_HOME_URL in ~/maipai-agent/agent.env "
                                                                         "and that Home is on, then say Hey Reachy again")
                raise Fault(message) from None
            self.cookie = client.cookie or self.cookie
            if outcome == "sleep":
                self.sleep_requested.set()
                self.sleep_reason = ""
            if self.sleep_requested.is_set():
                return
            raise Fault("Home closed the voice connection; say Hey Reachy to start again")
        finally:
            stop.set()
            self.live_client = None
            self.reply_open = False
            self.clip.reset()
            self.body.sleep()
            self.session_running = False
            self.shows.end()
            self.check_in_soon()
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if capture is not None and capture.returncode is None:
                capture.kill()
            if playback is not None:
                try:
                    playback.stdin.close()
                except OSError:
                    pass
                try:
                    playback.wait(2)
                except subprocess.TimeoutExpired:
                    playback.kill()
            if socket is not None:
                try:
                    await asyncio.wait_for(socket.close(), 2)
                except Exception:   # the socket is going away either way
                    pass

    async def _microphone(self, capture, held, woke_at):
        """Read 20 ms microphone blocks for the whole session, also while Home connects and while it speaks."""
        first = True
        want = FRAMES * CAPTURE_CHANNELS * 2
        count = AudioCount(time.monotonic())
        while True:
            try:
                raw = await capture.stdout.readexactly(want)
            except asyncio.IncompleteReadError:
                raise Fault("the microphone stopped (reachymini_audio_src); the kit puts the robot back to sleep, "
                            "say Hey Reachy to try again") from None
            if first:
                first = False
                emit(f"MIC {round((time.monotonic() - woke_at) * 1000)}")
            heard = mic_channel(raw)
            block = self.guard_block(heard, time.monotonic())
            told = count.block(block is not heard and block != heard, time.monotonic())
            if told:
                print(f"{time.strftime('%H:%M:%S')} {told}", file=sys.stderr, flush=True)
            self.body.mic.update(np.frombuffer(block, "<i2"), time.monotonic())
            self.clip.block(block)
            if self.session_running:             # only inside a conversation a wake opened
                self.shows.audio(block, speaking=self.reply_open)
            hold(held, block, HELD_BLOCKS)   # Home is slow to answer: keep the newest 5 s

    def guard_block(self, block, now):
        """The robot's own voice, or a replay of it, is sent to Home as silence, so it can never be an ask."""
        guard = getattr(self.body, "voice_guard", None)
        if guard is None:
            return block
        guard.heard(np.frombuffer(block, "<i2"), now)
        return bytes(len(block)) if guard.active(now) else block

    engagement = None

    def begin_soft(self):
        """A soft wake (the name heard in a sentence): watch whether Home takes it up or drops it."""
        from maipai_bot_host.presence.soft_word import Engagement

        self.engagement = Engagement(started=time.monotonic(), drop_after_s=self.quiet_wait_s)

    pending_woke = None         # a wake message owed to Home in this session (confirm_wake)
    quiet_wait_s = None         # Home's longest time to answer a quiet wake, once it has said so: the one definition of the wait

    def quiet_wake_wait(self, seconds):
        self.quiet_wait_s = float(seconds)
        if self.engagement is not None:
            self.engagement.drop_after_s = max(self.engagement.drop_after_s, min(30.0, self.quiet_wait_s))

    def engage(self, payload, now=None):
        """Feed Home's message to the soft wake's engagement: tell the service when it is taken up, or end the session quietly."""
        if self.engagement is None:
            return
        from maipai_bot_host.presence.soft_word import DROPPED, ENGAGED

        state = self.engagement.heard(payload) if isinstance(payload, dict) else None
        if state is None and now is not None:
            state = self.engagement.verdict(now)
        if state == ENGAGED:
            self.engagement = None
            emit("ENGAGED")
        elif state == DROPPED:
            self.engagement = None
            self.sleep_requested.set()
            self.sleep_reason = "soft_drop"

    async def _idle_watch(self, player, idle):
        """End the session when nothing is said or heard for idle.seconds."""
        while True:
            await asyncio.sleep(0.2)
            tick = getattr(self.body, "tick_turn_clock", None)
            if tick is not None:
                tick()
            self.engage(None, time.monotonic())
            if self.sleep_requested.is_set():
                return
            if idle.expired(speaking=not player.drained()):
                self.sleep_requested.set()
                return

    @staticmethod
    def _number(value, low, high):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            return None
        return float(max(low, min(high, value)))

    def perform_command(self, payload):
        """Act on one of Home's spoken commands (volume, turn, look_direction, face_front, hold_still).

        True when it was a command this robot performs and its numbers were usable; anything else is ignored. Every number is
        clamped here, again by the body helper, and the move itself goes through the capped move and the motion gate. The
        robot makes no sound: Home says the confirmation on the reply path."""
        name = payload.get("name") if isinstance(payload, dict) else None
        cap = self._number(payload.get("max_deg_per_s", FREE_SPEED_DEG_S), 5.0, FREE_SPEED_DEG_S) if isinstance(payload, dict) else None
        cap = FREE_SPEED_DEG_S if cap is None else cap
        if name == "volume":
            level = owner_volume.clamp_level(payload.get("level"))
            if level is None:
                return False
            emit(f"VOLUME {level}")          # the kit sets it through the daemon and stores it in its settings
            return True
        if name in ("scan", "seek"):
            yaw = self._number(payload.get("yaw_deg", payload.get("yaw")), -TURN_LIMIT_DEG, TURN_LIMIT_DEG)
            return self.body.seek(yaw)
        if name == "turn":
            yaw = self._number(payload.get("yaw_deg"), -180.0, 180.0)
            if yaw is None:
                return False
            return self.body.command({"command": "turn_by", "yaw_deg": yaw, "max_deg_per_s": cap})
        if name == "look_direction":
            yaw = self._number(payload.get("yaw_deg"), -LOOK_YAW_MAX_DEG, LOOK_YAW_MAX_DEG)
            pitch = self._number(payload.get("pitch_deg"), -LOOK_PITCH_MAX_DEG, LOOK_PITCH_MAX_DEG)
            if yaw is None or pitch is None:
                return False
            return self.body.command({"command": "look_by", "yaw_deg": yaw, "pitch_deg": pitch, "max_deg_per_s": cap})
        if name == "glance_sound":
            # A sound that is not speech (a bark, a door, a crash): a glance toward where it came from, then back to where it was looking.
            yaw = self._number(payload.get("yaw_deg"), -LOOK_YAW_MAX_DEG, LOOK_YAW_MAX_DEG)
            if yaw is None:
                yaw = self.body.recent_direction(time.monotonic())
            if yaw is None:
                return False
            return self.body.command({"command": "sound", "yaw_deg": yaw})
        if name == "face_front":
            return self.body.command({"command": "face_front", "max_deg_per_s": cap})
        if name == "aim":
            from maipai_bot_host.aim import parse_aim
            from home_body import FREE_MOVE_DEG_PER_S
            limits = AimLimits(-motion_gate.YAW_LIMIT_DEG, motion_gate.YAW_LIMIT_DEG,
                               motion_gate.PITCH_MIN_DEG, motion_gate.PITCH_MAX_DEG, FREE_MOVE_DEG_PER_S)
            aim = parse_aim(payload, limits)
            if aim is None:
                return False
            item = {"command": "aim", "aim_id": aim.aim_id, "max_deg_per_s": aim.max_deg_per_s, "hold_s": aim.hold_s}
            if aim.yaw_deg is not None:
                item["yaw_deg"] = aim.yaw_deg
            if aim.pitch_deg is not None:
                item["pitch_deg"] = aim.pitch_deg
            return self.body.command(item)
        if name == "hold_still":
            seconds = self._number(payload.get("seconds", 30.0), 1.0, 120.0)
            if seconds is None:
                return False
            return self.body.command({"command": "hold_still", "seconds": seconds})
        return False

    def reply_handler(self, client, player, idle):
        """What this robot does with each message Home sends (the shared client reads the socket and calls these)."""
        voice = self

        class Reply(DuplexHandler):
            socket = None

            def _socket(self):
                return self.socket or client.socket

            def audio(self, data):
                player.push(data)

            async def audio_start(self, generation):
                voice.engage({"type": "audio"})          # a soft wake Home answers is taken up
                player.start(generation or player.generation + 1)
                voice.reply_trace = voice.trace_id
                voice.reply_started = voice.reply_all_sent = False
                voice.reply_open = True
                await voice._trace(self._socket(), "robot_received")

            def flush(self, fade_ms):
                voice.reply_trace = None
                player.flush(fade_ms)
                voice.body.flush()

            async def command(self, payload):
                if voice.perform_command(payload):
                    idle.touch()
                    await voice._trace(self._socket(), "robot_action", payload.get("name"))
                elif payload.get("name") == "look_at_speaker":
                    now = time.monotonic()
                    direction = stable_target(voice.body.turn_samples, now)
                    if direction is None:
                        direction = voice.body.recent_direction(now, TURN_WINDOW_S)
                    voice.body.turn_to_speaker(now)
                    voice.body.seek(direction)
                elif payload.get("name") == "send_clip":
                    if voice.clip.ask(payload):
                        idle.touch()            # the person is waiting for this answer
                elif payload.get("name") == "send_evidence":
                    voice.evidence_on = True

            def reply_window(self, seconds):
                """Home expects an answer to the line being said (a question): tell the kit once it has played to its end."""
                idle.touch()
                asyncio.ensure_future(voice.listen_after_reply(player, seconds, idle))

            def look(self):
                voice.body.look_now()          # you finished asking: the picture that goes with it, taken now

            async def cue(self, payload):
                if payload.get("cue") != "go_on":     # a nod along is not Home taking up a quiet wake
                    voice.engage(payload)
                voice.body.cue(payload.get("cue"), payload.get("bearing_rad"), time.monotonic())
                await voice._trace(self._socket(), "robot_action", payload.get("cue"))

            def state(self, value):
                voice.engage({"type": "state", "value": value})
                if value == "listening":
                    voice.reply_all_sent = True     # Home says this once it has sent the whole reply
                    voice.reply_open = False
                emit(f"STATE {value}")
                voice.body.state(value)

            def mood(self, mood):
                voice.shows.mood(mood)

            def transcript(self, role, text):
                if role == "assistant":
                    text = voice.shows.reply(text)
                elif role == "user":
                    voice.shows.heard(text)
                emit(f"{'USER' if role == 'user' else 'ASSISTANT'} {text}")
                if role in ("user", "assistant") and mind_tap._watch():
                    mind_tap.event("sense" if role == "user" else "do", "words_heard" if role == "user" else "words_said", lambda: str(text)[:300])
                if role == "assistant":
                    idle.touch()             # an actual reply extends the session
                elif role == "user":
                    idle.heard()             # words only buy the reply time to start

            def floor(self, is_open, seconds, reason):
                print(f"{time.strftime('%H:%M:%S')} floor: {'open ' + format(seconds or 0, 'g') + ' s' if is_open else 'closed (' + str(reason) + ')'}",
                      file=sys.stderr, flush=True)
                if is_open:
                    voice.engage({"type": "state", "value": "thinking"})    # Home took a quiet wake up: it is no longer dropped
                voice.body.floor(is_open, seconds, reason)

            def quiet_wake_wait(self, seconds):
                voice.quiet_wake_wait(seconds)

            def other(self, kind, payload):
                voice.hub_says(kind, payload)
                if kind == "trace":
                    voice.trace_id = str(payload.get("id") or "") or None if payload.get("on") else None
                    if voice.trace_id is None:
                        voice.reply_trace = None
                    # "words" is Home's say on whether this turn's lines may be written down (never for a child or teen).
                    emit(f"TRACE {('on words' if payload.get('words') is True else 'on') if payload.get('on') else 'off'}")

            def drained(self):
                return player.drained()

        return Reply()

    async def listen_after_reply(self, player, seconds, idle, wait_s=reply_listen.PLAYED_WAIT_S, step_s=0.1):
        """Print "LISTEN <seconds>" for the kit when the line Home wants answered has been heard to its end, so the window is
        not used up by a long line. A line the robot said by itself has no audio here and is reported at once."""
        deadline = time.monotonic() + wait_s
        while (self.reply_open or not player.drained()) and time.monotonic() < deadline:
            await asyncio.sleep(step_s)
        idle.touch()
        emit(f"LISTEN {seconds:g}")

    async def tell_said(self, text):
        """The robot said this line by itself (an announce). In a session Home hears of it now; otherwise in the next hello."""
        waited = 0.0
        while self.live_client is not None and getattr(self.live_client, "socket", None) is None and waited < reply_listen.CONNECT_WAIT_S:
            await asyncio.sleep(0.1)        # a session is opening (the announce woke the robot): its hello has gone, so wait for the socket
            waited += 0.1
        socket = getattr(self.live_client, "socket", None)
        if socket is None:
            self.said, self.said_at = text, time.monotonic()
            return False
        try:
            await socket.send(json.dumps(duplex_wire.said(text)))
        except Exception as exc:
            print(f"could not tell Home what the robot said ({type(exc).__name__}); the answer may need the robot's name", file=sys.stderr, flush=True)
            return False
        return True

    async def _listen(self, socket, player, idle):
        """Apply what Home sends on one socket (the session itself runs the same handler through the shared client)."""
        handler = self.reply_handler(None, player, idle)
        handler.socket = socket
        if await DuplexClient._listen(socket, handler) == "sleep":
            self.sleep_requested.set()
            self.sleep_reason = ""

    async def _trace(self, socket, stage, reason=None):
        """Tell Home one stage of the traced reply. Does nothing while the trace is off."""
        if not self.reply_trace:
            return
        note = {"type": "trace", "id": self.reply_trace, "stage": stage}
        if reason:
            note["reason"] = str(reason)
        await socket.send(json.dumps(note))

    async def _trace_play(self, socket, player):
        """Report when the traced reply starts to be heard and when it has all been played."""
        if not self.reply_trace:
            return
        if not self.reply_started and player.position_ms() > 0:
            self.reply_started = True
            self._mind_play_started = time.monotonic()
            mind_tap.event("do", "speaking", "started")
            await self._trace(socket, "robot_play_started")
        if self.reply_started and self.reply_all_sent and player.drained():
            await self._trace(socket, "robot_play_finished")
            duration = max(0.0, time.monotonic() - getattr(self, "_mind_play_started", time.monotonic()))
            mind_tap.event("do", "speaking", "finished", reason=lambda: f"duration {duration:.2f} s")
            self.reply_trace = None

    async def _direction(self, socket, player):
        """Forward local speech direction without blocking audio or owning session health."""
        loop = asyncio.get_running_loop()
        while True:
            try:
                # return_exceptions: without it, a read that has just failed can replace a cancel with its own error,
                # which is ignored below, and the session that canceled this task then waits for it for ever
                read = await asyncio.gather(
                    loop.run_in_executor(None, _get_json, DOA_URL),
                    loop.run_in_executor(None, _get_json, FULL_STATE_URL), return_exceptions=True)
                for result in read:
                    if isinstance(result, BaseException):
                        raise result
                doa, full = read
                if os.environ.get("AGENT_TURN_TRACE"):
                    await loop.run_in_executor(None, trace_turn, os.environ["AGENT_TURN_TRACE"], doa, full,
                                               player.ahead_s() > 0)
                face = None
                if self.evidence_on:
                    if self.evidence is None:
                        self.evidence = SourceEvidence(mic_array_seam())
                    try:
                        face = await loop.run_in_executor(None, daemon_link.read_face, _get_json)
                    except Exception:
                        face = None
                mic_active = self.body.mic.speech_like(time.monotonic())
                burst = self.body.mic.take_burst(time.monotonic())
                self.body.on_poll(time.monotonic(), doa, full, mic_active, player.ahead_s() > 0, loud=self.body.mic.active(time.monotonic()),
                                   impulse=bool(burst and burst["impulse"]), burst=burst)
                direction = room_direction(doa, full) if self.body.bearing_live(time.monotonic()) else None
                own = self.body.voice_guard.active(time.monotonic())
                if own and not getattr(self, "_mind_self_voice", False):
                    self._mind_self_voice = True
                    mind_tap.event("sense", "self_voice", "active")
                elif not own:
                    self._mind_self_voice = False
                if direction is not None and player.ahead_s() <= 0 and not own:
                    await socket.send(json.dumps(source_feed.direction_message(direction)))
                if own and self.evidence_on and player.ahead_s() <= 0:
                    sample = self.evidence.sample(doa, full, face, time.monotonic(), False, self_voice=True, room=self.room)
                    if sample is not None:
                        await socket.send(json.dumps(source_feed.evidence_message(sample)))
                elif direction is not None and player.ahead_s() <= 0:
                    if self.evidence_on:
                        sample = self.evidence.sample(doa, full, face, time.monotonic(),
                                                      time.monotonic() >= self.body.turning_until,
                                                      loudspeaker=self.body.loudspeaker, room=self.room)
                        if sample is not None:
                            await socket.send(json.dumps(source_feed.evidence_message(sample)))
                if not (direction is not None and player.ahead_s() <= 0) and self.evidence_on:
                    self.evidence.sample(doa, full, face, time.monotonic(),
                                         time.monotonic() >= self.body.turning_until)
            except asyncio.CancelledError:
                raise
            except Exception:
                pass                       # state polling and direction hints never own the session
            await asyncio.sleep(DOA_POLL_S)

    @staticmethod
    def _play(player, playback, stop, body, spk=None):
        """Hand reply blocks to the sound card on the clock, never far ahead of the speaker.

        Holds the speaker (speaker.py, priority HOME) while a reply plays, so no cue or canned line mixes with it;
        a help line (SAFETY) may ask Home's turn to stop, and it does until the help line is done."""
        spk = spk or speaker.DEFAULT
        lease, last = None, 0.0
        while not stop.is_set():
            chunk = player.take()
            if chunk is None:
                if lease is not None and time.monotonic() - last > HOME_HOLD_S:
                    lease.release()
                    lease = None
                time.sleep(0.005)
                continue
            if lease is None:
                lease = spk.claim(speaker.HOME, HOME_TTL_S, "home")
                waited = 0.0
                while (lease is None and waited < HOME_WAIT_S and not stop.is_set()
                       and (spk.holder_prio() or speaker.HOME) < speaker.HOME):      # a cue or canned line is short: wait, never drop the reply
                    time.sleep(0.05)
                    waited += 0.05
                    lease = spk.claim(speaker.HOME, HOME_TTL_S, "home")
            elif lease.valid():
                lease.renew(HOME_TTL_S)
            else:
                lease.release()
                lease = None
            last = time.monotonic()
            try:
                play_at_ns = time.monotonic_ns() + int(player.ahead_s() * 1_000_000_000)
                body.audio(chunk, play_at_ns)
                guard = getattr(body, "voice_guard", None)
                if guard is not None:
                    guard.played(chunk, play_at_ns / 1e9)
                if lease is not None:       # without the speaker this block is skipped, but the clock and the body's mouth go on
                    playback.stdin.write(np.repeat(chunk, 2).tobytes())   # the sink takes two channels
                    playback.stdin.flush()
            except (OSError, ValueError):
                return
            player.wrote(chunk)
            take_gap = getattr(player, "take_gap", None)
            gap = take_gap() if take_gap is not None else None
            if gap is not None:
                seconds, kind = gap
                reason = "waiting for Home" if kind == "waiting" else "this robot was late"
                emit(f"playback: reply audio ran dry for {seconds:.2f} s ({reason})")
            ahead = player.ahead_s()
            if ahead > LEAD_S:
                time.sleep(ahead - LEAD_S)
        if lease is not None:
            lease.release()

    async def run_session(self, woke_at):
        try:
            await self.session(woke_at)
            if self.sleep_requested.is_set():
                mind_tap.mode("sleeping", "asleep command" if self.sleep_reason != "quiet" else "quiet timeout")
                emit(f"SLEEP {self.sleep_reason}".strip())
        except asyncio.CancelledError:
            if not getattr(self, "rewaking", False):     # ended for a wake word: the new session's lines follow (end_for_wake)
                emit("CLOSED asleep")
            raise
        except Fault as fault:
            emit(f"CLOSED {fault}")
        except Exception as exc:   # anything else ends this session only; the client stays up for the next wake
            emit(f"CLOSED the voice session stopped ({type(exc).__name__}: {exc}); say Hey Reachy to start again")
        finally:
            self.room = None


def apply_features(body, data):
    """Home's camera settings, sent by the kit as one "features {json}" line."""
    if "camera_off" in data:
        type(body).camera_off = bool(data["camera_off"])
    if "stare" in data:
        on, sensitivity = data["stare"]
        body.set_stare(on and not type(body).camera_off, sensitivity)
    for name in ("hand_gestures", "gaze_interest", "smile_reflex", "follow_gaze", "liveliness"):
        if name in data:
            getattr(body, "set_" + name)(data[name])


async def heartbeat(voice, loop):
    said = ""
    clips_said = ""
    away = False
    while True:
        try:
            await loop.run_in_executor(None, voice.check_in)
            said = ""
            if away:
                away = False
                mind_tap.mode("idle", "Home link restored")
                emit("HOME back")
            result = await loop.run_in_executor(None, voice.sync_clips)
            if result == "updated" or (result != clips_said and result not in ("same", "none")):
                print(f"recorded lines from Home: {result}", file=sys.stderr, flush=True)
            clips_said = result
        except Exception as fault:
            message = str(fault) or type(fault).__name__
            if message != said:      # once per fault, not once a minute
                said = message
                print(f"check-in failed: {message}; the heartbeat will retry", file=sys.stderr, flush=True)
            if not away and home_pair.unreachable(message):
                away = True
                mind_tap.mode("reconnecting", "Home link lost")
                emit("HOME away")
        await asyncio.sleep(AWAY_CHECK_IN_S if away else CHECK_IN_S)


async def main():
    loop = asyncio.get_running_loop()
    commands = asyncio.Queue()

    def read_commands():
        for line in sys.stdin:
            loop.call_soon_threadsafe(commands.put_nowait, line.strip())
        loop.call_soon_threadsafe(commands.put_nowait, "quit")

    threading.Thread(target=read_commands, daemon=True).start()
    voice = HomeVoice()
    forward_hearing_help(voice)
    async def mind_ticks():       # so a viewer who opens the Mind page sees the current mode at once
        while True:
            mind_tap.tick()
            await asyncio.sleep(1)
    ticking = asyncio.ensure_future(mind_ticks())  # noqa: F841  (kept so the task is not collected)
    paired = voice.paired()
    mind_tap.mode("idle", "Home session started")
    emit("UP paired" if paired else "UP unpaired")
    if paired and voice.base:
        def warm():     # sign in now, so the first wake does not wait for it
            try:
                voice.sign_in()
            except Fault as fault:
                print(f"sign-in will be retried at the next wake: {fault}", file=sys.stderr, flush=True)
        loop.run_in_executor(None, warm)
    beat = asyncio.create_task(heartbeat(voice, loop)) if paired and voice.base else None  # noqa: F841 - kept so it is not collected

    lines = set()          # live line requests in flight, kept so they are not collected mid-flight

    async def answer_line(seq, event):
        path = await loop.run_in_executor(None, voice.live_line, event)
        emit(f"LINE {seq} {path}")

    task = None
    while True:
        command = await commands.get()
        if command == "wake" or command.startswith("wake "):
            if task is not None and not task.done() and "by=wake_word" in command.split():
                await end_for_wake(voice, task)          # the wake word in an open conversation: start again as a wake
            if task is None or task.done():
                voice.body.wake_bearing, voice.woke = None, None            # "wake [<degrees>] [by=<who>]"
                voice.wake_deg, voice.room = None, None
                for word in command.split()[1:]:
                    if word.startswith("room="):
                        voice.room = wake_room(word)
                        continue
                    if word.startswith("by="):
                        voice.woke = word[3:]                              # a person woke it: wake_word or antenna
                        continue
                    try:
                        voice.body.wake_bearing = float(word)              # where the wake word came from
                        voice.wake_deg = voice.body.wake_bearing           # the body uses its copy once; this one goes to Home
                    except ValueError:
                        pass
                voice.connect_first, voice.mic_released = False, None
                voice.engagement = None
                if voice.woke == "soft_word":
                    voice.begin_soft()
                voice.sleep_requested.clear()
                voice.sleep_reason = "quiet"       # the idle clock owns this session unless sleep is asked for first
                task = asyncio.create_task(voice.run_session(time.monotonic()))
        elif command == "reconnect":
            if task is None or task.done():        # the kit's retry while Home is away: connect first, microphone after
                voice.body.wake_bearing, voice.woke, voice.engagement = None, None, None
                voice.wake_deg, voice.room = None, None
                voice.connect_first, voice.mic_released = True, asyncio.Event()
                voice.sleep_requested.clear()
                voice.sleep_reason = "quiet"
                task = asyncio.create_task(voice.run_session(time.monotonic()))
        elif command == "confirmed" or command.startswith("confirmed "):
            if task is not None and not task.done():
                try:
                    bearing = float(command.split()[1])
                except (IndexError, ValueError):
                    bearing = None
                confirm_wake(voice, bearing)
        elif command == "mic":
            if voice.mic_released is not None:
                voice.mic_released.set()
        elif command.startswith("said "):
            text = reply_listen.said_text(command)
            if text:
                await voice.tell_said(text)
        elif command.startswith("features "):
            try:
                apply_features(voice.body, json.loads(command[len("features "):]))
            except (ValueError, TypeError) as exc:
                print(f"a setting from Home was not understood ({type(exc).__name__}); set it again in Home", file=sys.stderr, flush=True)
        elif command.startswith("body "):
            try:
                item = json.loads(command[len("body "):])
                if isinstance(item, dict):
                    voice.body.command(item)
            except (ValueError, TypeError) as exc:
                print(f"a body command from the kit was not understood ({type(exc).__name__})", file=sys.stderr, flush=True)
        elif command.startswith("handling "):
            parts = command.split(maxsplit=2)
            seq, event = parts[1], (parts[2] if len(parts) > 2 else "")
            lines.add(asyncio.create_task(answer_line(seq, event)))      # a slow Home never holds up the next command
            lines = {t for t in lines if not t.done()}
        elif command in ("sleep", "quit"):
            if task is not None and not task.done():
                if command == "sleep":
                    voice.sleep_requested.set()
                    voice.sleep_reason = ""
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
                else:
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
            else:
                voice.body.sleep()
            if command == "quit":
                return


def confirm_wake(voice, bearing=None):
    """The kit heard the wake word while a quiet wake was open: a person called the robot. The listening signs come on now
    (until 2027-01-02 they waited for Home's first answer, about 15 s), the head may turn, and Home judging the first words
    as not for the robot no longer ends the session. Home is told in the same session (`woke`), with where the word was
    said: on 2027-01-02 the robot knew and Home refused the request as a screen's."""
    from maipai_bot_host.speech import duplex_wire

    voice.pending_woke = duplex_wire.woke("wake_word", None if bearing is None else wake_rad(bearing))
    voice.woke = "wake_word"
    voice.engagement = None
    voice.body.quiet_wake = False
    voice.body.home_listening = True
    voice.body.listen_pose(True, "woke by wake_word during a quiet wake, Home hears the microphone")


async def end_for_wake(voice, task):
    """End the open session because somebody said the wake word in it, without telling the kit a conversation closed:
    the kit takes CLOSED for a lost Home. The session that follows greets Home as woken by the wake word, which Home
    answers; the name inside an open conversation it only reads from the words, and it missed it (owner, 2027-01-01)."""
    voice.rewaking = True
    try:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    finally:
        voice.rewaking = False


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
