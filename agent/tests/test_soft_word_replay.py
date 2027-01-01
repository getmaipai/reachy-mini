"""Replay of the nine clicks the robot woke on (2026-12-25, 98be7b80) and one stretch of speech, through the real wake listener loop,
the real overheard keeper and the service's words route. The sound is synthetic (loud noise for clicks and speech): it proves the
rules on sound of that shape, not the recognition of a voice. A recorded "Reachy, what time is it" on the robot is still unproven."""
import os
import stat
import sys
import textwrap

import numpy as np
import pytest

import overheard_keeper
import wake_listener
from test_soft_word_wake import asleep, on
from test_stare_rest import rig  # noqa: F401  (the fixture and the rig)
from test_wake_mic_busy import FakeDetector

BLOCK = 1280
SILENCE_AFTER = 15                      # 1.2 s of quiet between sounds
CLICKS = [1, 1, 2, 2, 3, 3, 4, 5, 6]    # loud blocks of 80 ms: the nine dropped wakes were 0.1 to 0.9 s of sound including the hang
SPEECH = 19                             # 1.5 s, "Reachy, what time is it"


def block(loud, rng):
    return (rng.normal(0, 4000 if loud else 25, BLOCK)).astype(np.int16)


def stream():
    rng = np.random.default_rng(7)
    parts = [("silence", [block(False, rng) for _ in range(20)])]
    for n in CLICKS:
        parts.append(("click", [block(True, rng) for _ in range(n)] + [block(False, rng) for _ in range(SILENCE_AFTER)]))
    parts.append(("speech", [block(True, rng) for _ in range(SPEECH)] + [block(False, rng) for _ in range(SILENCE_AFTER)]))
    return parts


def card(tmp_path, blocks):
    pcm = tmp_path / "audio.pcm"
    pcm.write_bytes(b"".join(b.tobytes() for b in blocks))
    script = tmp_path / "bin" / "arecord"
    script.parent.mkdir()
    counter = tmp_path / "opens"
    script.write_text(textwrap.dedent(f"""\
        #!{sys.executable}
        import os, sys
        n = int(open({str(counter)!r}).read()) if os.path.exists({str(counter)!r}) else 0
        open({str(counter)!r}, "w").write(str(n + 1))
        if n != 0:
            sys.stderr.write("arecord: main: audio open error: Device or resource busy\\n")
            sys.exit(1)
        sys.stdout.buffer.write(open({str(pcm)!r}, "rb").read())
        """))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)


def run_listener(tmp_path, monkeypatch, capsys, blocks):
    models = tmp_path / "models"
    models.mkdir()
    for name in ("melspectrogram.onnx", "embedding_model.onnx", "hey_reachy.onnx"):
        (models / name).write_bytes(b"")
    monkeypatch.setattr(wake_listener, "Detector", FakeDetector)
    FakeDetector.scores = []
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("AGENT_MIC_OPEN_WAIT_S", "1.0")
    monkeypatch.setenv("AGENT_MIC_RETRY_S", "0.02")
    monkeypatch.setattr(sys, "argv", ["wake_listener.py", "--models", str(models), "--threshold", "0.6"])
    monkeypatch.setattr(wake_listener.signal, "signal", lambda *a: None)
    card(tmp_path, blocks)
    with pytest.raises(SystemExit):
        wake_listener.main()
    return capsys.readouterr().out.splitlines()


def test_clicks_wake_nothing_and_speech_wakes_with_a_clip_of_it(tmp_path, monkeypatch, capsys):
    import agent_service
    parts = stream()
    lines = run_listener(tmp_path, monkeypatch, capsys, [b for _, bs in parts for b in bs])
    bursts = [float(x.split()[1]) for x in lines if x.startswith("BURST")]
    assert bursts and max(bursts) >= agent_service.WORDS_MIN_S              # the speech is a burst the words route takes
    assert sum(b >= agent_service.WORDS_MIN_S for b in bursts) == 1          # and no click is

    # the service reads those same lines
    service, events = rig(monkeypatch)
    monkeypatch.setattr(agent_service, "SOFT_WORD_MODE", "words")
    service.name_q = agent_service.queue.Queue()
    service.cooldown = 0.0
    asleep(service)
    on(service)
    monkeypatch.setattr(service, "_run", lambda fn, *a: fn(*a))
    clock = {"t": 0.0}
    keeper = overheard_keeper.Keeper(str(tmp_path / "req"), str(tmp_path / "clip"), str(tmp_path / "meta"))

    def take():
        import json
        open(keeper.request, "w").write(json.dumps({"look_started_s": clock["t"] - 0.5, "window_s": 4.0, "quiet": False}))
        keeper.serve()
        meta = json.load(open(keeper.meta))
        return (meta, open(keeper.clip, "rb").read()) if meta.get("ok") else None

    monkeypatch.setattr(service, "take_overheard", take)
    woke = []
    # replay the audio through the keeper in step with the burst rule, as the listener does, and ask at each burst end
    from maipai_bot_host.presence.wake_stats import Bursts
    voiced, burst = overheard_keeper.Voiced(), Bursts()
    for part, blocks in parts:
        for b in blocks:
            clock["t"] += 0.08
            keeper.add(b, clock["t"])
            length = burst.feed(voiced(b))
            if length is not None:
                service.name_q.put("NAME 1.00 words") if length >= agent_service.WORDS_MIN_S else None
                service.take_names(agent_service.time.time(), waiting=True)
                if getattr(service.home, "woke_by", None) == "soft_word":
                    woke.append(part)
                asleep(service)
                service.home.woke_by = None
                service.cooldown = 0.0
                service.soft.quiet_until = 0.0
    assert woke == ["speech"], woke
