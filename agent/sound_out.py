"""How a recorded sound reaches the speaker: aplay on the robot's sink, and the daemon only when aplay cannot.

Found on a robot (2026-12-17): the daemon's /api/media/play_sound answered 200 and opened no playback stream, asleep or awake,
before and after a daemon restart, so no line was heard. `aplay -D plug:reachymini_audio_sink` on the same file was heard. The
sink is the dmix device Home's voice already plays through (home_client.py), so the two share the card. The volume is the
card's own level, which the daemon's /api/volume/set sets, so it applies here unchanged.

The speaker owner (speaker.py) still decides who may play; this only makes the sound. Standard library only: the kit and the
body helper run under different Pythons and both import it.
"""
import os
import signal
import subprocess
import time

SINK = os.environ.get("AGENT_SOUND_SINK", "plug:reachymini_audio_sink")
PID_FILE = os.environ.get("AGENT_SOUND_PID", "/tmp/maipai-aplay.pid")    # the aplay now playing, so another process can stop it
PLAY, STOP = "/api/media/play_sound", "/api/media/stop_sound"
STOPPED = ("Interrupted system call", "Aborted by signal")    # what aplay says when it was told to stop: it then exits 1, not by signal


def _kill(pid):
    """Stop one aplay. False when that process is gone or is not aplay (a pid can be used again)."""
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            if b"aplay" not in f.read():
                return False
    except OSError:
        return False
    try:
        os.kill(pid, signal.SIGTERM)
        return True
    except OSError:
        return False


def stop(post=None):
    """End the sound playing now, for a line that cuts in. The daemon is asked only when no aplay of ours was playing."""
    try:
        with open(PID_FILE) as f:
            pid = int(f.read().strip() or 0)
    except (OSError, ValueError):
        pid = 0
    if pid and _kill(pid):
        return True
    if post is not None:
        try:
            post(STOP, timeout=2)
        except Exception:
            pass
    return False


def play(path, post, log, seconds, sleep=time.sleep):
    """Play one wav and return when it has ended. True when it played to the end, False when it failed or was cut off.

    post(path, body, timeout=) is the daemon call for the fallback; log(message) gets one line when aplay fails."""
    try:
        proc = subprocess.Popen(["aplay", "-q", "-D", SINK, path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except OSError as ex:
        return _through_daemon(path, post, log, seconds, sleep, f"aplay did not start ({ex})")
    try:
        with open(PID_FILE, "w") as f:
            f.write(str(proc.pid))
    except OSError:
        pass
    try:
        _, err = proc.communicate(timeout=seconds + 5)
    except subprocess.TimeoutExpired:
        proc.kill()
        _, err = proc.communicate()
    finally:
        _forget(proc.pid)
    if proc.returncode == 0:
        return True
    if proc.returncode in (-signal.SIGTERM, -signal.SIGKILL):
        return False                    # a line that cut in stopped it: nothing failed and it is not played again
    reason = (err or b"").decode(errors="replace").strip().splitlines()
    if any(said in line for said in STOPPED for line in reason):
        return False                    # the same cut-in, seen as an exit code
    return _through_daemon(path, post, log, seconds, sleep, f"aplay on {SINK} failed (exit {proc.returncode}: {reason[-1] if reason else 'no message'})")


def _forget(pid):
    try:
        with open(PID_FILE) as f:
            if f.read().strip() == str(pid):
                os.remove(PID_FILE)
    except OSError:
        pass


def _through_daemon(path, post, log, seconds, sleep, why):
    name = os.path.basename(path)
    try:
        post(PLAY, {"file": path}, timeout=5)
    except Exception as ex:
        log(f"could not play {name}: {why}, and the daemon could not play it either ({ex}). Check the speaker with: aplay -D {SINK} {path}")
        return False
    log(f"{name}: {why}, so the daemon was asked to play it. If you hear nothing, check the speaker with: aplay -D {SINK} {path}")
    sleep(seconds)
    return True
