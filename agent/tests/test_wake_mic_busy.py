"""The wake listener keeps the microphone through a busy card: it drives the real listener loop against a fake sound card.

The fake `arecord` stands in for the card. A busy card prints Pollen's "Device or resource busy" line and exits at once, as the
real one does while the daemon or the Home voice client still holds the device.
"""
import os
import stat
import sys
import textwrap

import pytest

import wake_listener


def fake_card(tmp_path, busy_first, blocks):
    """Install a fake arecord: the first `busy_first` opens are busy, the next one streams `blocks` silent frames, later opens are busy."""
    counter = tmp_path / "opens"
    script = tmp_path / "bin" / "arecord"
    script.parent.mkdir()
    script.write_text(textwrap.dedent(f"""\
        #!{sys.executable}
        import os, sys
        n = int(open({str(counter)!r}).read()) if os.path.exists({str(counter)!r}) else 0
        open({str(counter)!r}, "w").write(str(n + 1))
        if n != {busy_first}:
            sys.stderr.write("arecord: main: audio open error: Device or resource busy\\n")
            sys.exit(1)
        for _ in range({blocks}):
            sys.stdout.buffer.write(bytes(1280 * 2))
            sys.stdout.buffer.flush()
        """))
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return counter


class FakeDetector:
    scores = []

    def __init__(self, models):
        self.embs, self.i = None, 0

    def feed(self, block):
        self.i += 1
        return self.scores[self.i - 1] if self.i <= len(self.scores) else 0.0

    def reset(self):
        pass


@pytest.fixture
def listener(tmp_path, monkeypatch):
    models = tmp_path / "models"
    models.mkdir()
    for name in ("melspectrogram.onnx", "embedding_model.onnx", "hey_reachy.onnx"):
        (models / name).write_bytes(b"")
    monkeypatch.setattr(wake_listener, "Detector", FakeDetector)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("AGENT_MIC_OPEN_WAIT_S", "1.0")
    monkeypatch.setenv("AGENT_MIC_RETRY_S", "0.02")
    monkeypatch.setattr(sys, "argv", ["wake_listener.py", "--models", str(models), "--threshold", "0.6"])
    monkeypatch.setattr(wake_listener.signal, "signal", lambda *a: None)
    FakeDetector.scores = []
    return tmp_path


def run(capsys):
    with pytest.raises(SystemExit) as stop:
        wake_listener.main()
    out = capsys.readouterr()
    return str(stop.value), out.out.splitlines(), out.err


def test_a_card_that_is_busy_twice_is_opened_on_the_third_try(listener, capsys):
    fake_card(listener, busy_first=2, blocks=6)
    FakeDetector.scores = [0.0, 0.0, 0.9]
    why, lines, err = run(capsys)
    assert "WAKE 0.90" in lines, "the word was heard on the stream the listener finally opened"
    assert lines.index("READY") < lines.index("WAKE 0.90")
    assert lines[:lines.index("READY")] == ["BUSY", "BUSY"], "each busy open is reported once so the service can count it"


def test_ready_is_printed_only_when_audio_flows(listener, capsys):
    fake_card(listener, busy_first=99, blocks=0)
    why, lines, err = run(capsys)
    assert "READY" not in lines, "a card that never opened must not report the microphone as open"
    assert "busy" in why.lower()


def test_a_stream_that_ends_is_reopened_without_a_thirty_second_gap(listener, capsys):
    counter = fake_card(listener, busy_first=0, blocks=4)
    run(capsys)
    assert int(counter.read_text()) > 1, "the listener tried the card again itself instead of exiting at once"


def test_a_near_miss_is_reported_with_its_score(listener, capsys):
    fake_card(listener, busy_first=0, blocks=4)
    FakeDetector.scores = [0.0, 0.52, 0.0]
    why, lines, err = run(capsys)
    assert "NEAR 0.52" in lines


def test_a_failing_speech_counter_is_switched_off_and_never_costs_the_wake_word(listener, capsys, monkeypatch):
    import overheard_keeper

    class Broken:
        def __call__(self, block):
            raise ValueError("boom")

    monkeypatch.setattr(overheard_keeper, "Voiced", Broken)
    fake_card(listener, busy_first=0, blocks=6)
    FakeDetector.scores = [0.0, 0.9]
    why, lines, err = run(capsys)
    assert "WAKE 0.90" in lines and "speech counters are off: ValueError: boom" in err
