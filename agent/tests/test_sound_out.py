"""Lines and cues play through aplay on the robot's sink. Found on a robot (2026-12-17): the daemon's play_sound answers 200 and
opens no playback stream, so nothing was heard; aplay on the same sink was. The daemon is only the fallback."""
import signal

import home_body
import agent_service
import pytest
import sound_out
import speaker


class Proc:
    def __init__(self, code=0, err=b""):
        self.pid, self.returncode, self._code, self._err, self.killed = 4242, None, code, err, False

    def communicate(self, timeout=None):
        self.returncode = self._code
        return b"", self._err


@pytest.fixture
def out(tmp_path, monkeypatch):
    """One clip, a free speaker, and a record of every aplay started, every daemon call and every log line."""
    seen = {"aplay": [], "posts": [], "log": [], "killed": [], "procs": []}
    seen["next"] = lambda: Proc()

    def popen(args, **kwargs):
        seen["aplay"].append(args)
        proc = seen["next"]()
        seen["procs"].append(proc)
        return proc

    monkeypatch.setattr(sound_out.subprocess, "Popen", popen)
    monkeypatch.setattr(sound_out, "PID_FILE", str(tmp_path / "aplay.pid"))
    monkeypatch.setattr(sound_out, "_kill", lambda pid: seen["killed"].append(pid) or True)
    monkeypatch.setattr(speaker, "DEFAULT", speaker.Speaker(str(tmp_path / "lease.json"), pid_alive=lambda pid: True))
    monkeypatch.setattr(agent_service, "post", lambda path, body=None, timeout=30: seen["posts"].append(path))
    monkeypatch.setattr(agent_service, "log", seen["log"].append)
    monkeypatch.setattr(agent_service.time, "sleep", lambda s: None)
    monkeypatch.setattr(agent_service, "_wav_seconds_read", lambda path: 1.0)
    seen["clip"] = str(tmp_path / "line_carry_1.wav")
    open(seen["clip"], "w").close()
    return seen


def test_a_line_plays_through_aplay_on_the_sink_and_the_daemon_is_not_asked(out):
    agent_service.play(out["clip"])
    assert out["aplay"] == [["aplay", "-q", "-D", "plug:reachymini_audio_sink", out["clip"]]]
    assert out["posts"] == [] and out["log"] == []


def test_a_failed_aplay_is_logged_and_the_daemon_plays_it_instead(out):
    out["next"] = lambda: Proc(code=1, err=b"aplay: main:831: audio open error: Device or resource busy\n")
    agent_service.play(out["clip"])
    assert out["posts"] == ["/api/media/play_sound"]
    assert len(out["log"]) == 1 and "Device or resource busy" in out["log"][0] and "daemon" in out["log"][0]


def test_a_robot_without_aplay_still_plays_through_the_daemon(out, monkeypatch):
    def missing(args, **kwargs):
        raise FileNotFoundError("aplay")
    monkeypatch.setattr(sound_out.subprocess, "Popen", missing)
    agent_service.play(out["clip"])
    assert out["posts"] == ["/api/media/play_sound"] and len(out["log"]) == 1


def test_a_cut_in_stops_the_sound_that_was_playing_and_a_stopped_sound_is_not_played_again(out):
    cue = speaker.DEFAULT.claim(speaker.OTHER, 5, "cue")
    assert cue
    with open(sound_out.PID_FILE, "w") as f:
        f.write("777")                                    # the cue's aplay, started by this or another kit process
    agent_service.play(out["clip"])
    assert out["killed"] == [777]
    assert len(out["aplay"]) == 1 and out["posts"] == []
    # the sound that was cut off ends with SIGTERM: that is not a failure, so no log line and no second try through the daemon
    out["next"] = lambda: Proc(code=-signal.SIGTERM)
    cue.release()
    posts, logs = [], []
    assert sound_out.play("/tmp/cue.wav", lambda path, body=None, timeout=5: posts.append(path), logs.append, 1.0, sleep=lambda s: None) is False
    assert posts == [] and logs == []


def test_the_body_helpers_canned_line_uses_aplay_too(out):
    posts = []
    assert home_body.say_line(out["clip"], lambda path, body=None, timeout=5: posts.append(path), spk=speaker.DEFAULT, seconds=0.0)
    assert out["aplay"] == [["aplay", "-q", "-D", "plug:reachymini_audio_sink", out["clip"]]] and posts == []


@pytest.mark.parametrize("err", [b"aplay: pcm_write:2178: write error: Interrupted system call\n",
                                 b"Aborted by signal Terminated...\n"])
def test_an_aplay_that_caught_the_stop_and_exited_1_is_not_played_again(err):
    """Found on a robot (2026-12-21): aplay catches SIGTERM and exits 1, so a put-down line cut off by a carry line was
    played again by the daemon, over the carry line."""
    proc = Proc(code=1, err=err)
    posts, logs = [], []
    original = sound_out.subprocess.Popen
    sound_out.subprocess.Popen = lambda *a, **k: proc
    try:
        played = sound_out.play("/tmp/move-down-04.wav", lambda path, body=None, timeout=5: posts.append(path), logs.append, 1.0, sleep=lambda s: None)
    finally:
        sound_out.subprocess.Popen = original
    assert played is False and posts == [] and logs == []
