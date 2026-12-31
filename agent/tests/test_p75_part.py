"""P75, part: the real wake listener loop hears a ringing phone on a fake sound card and the agent logs it.

Missing: asking the robot to find the phone, turning to the sound, and any trial on a robot.
"""
import stat
import sys
from types import SimpleNamespace

import numpy as np
import pytest

import agent_service
import wake_listener
from test_wake_mic_busy import FakeDetector, listener  # noqa: F401  (the listener fixture)


def ringing_card(tmp_path):
    t = np.arange(2 * 16000) / 16000
    burst = 0.2 * (np.sin(2 * np.pi * 440 * t) + np.sin(2 * np.pi * 480 * t))
    audio = np.concatenate([np.concatenate([burst, np.zeros(4 * 16000)])] * 3)
    (tmp_path / "ring.raw").write_bytes((audio * 32767).astype(np.int16).tobytes())
    script = tmp_path / "bin" / "arecord"
    script.parent.mkdir()
    script.write_text(f"#!{sys.executable}\nimport os, sys\nflag = {str(tmp_path / 'once')!r}\n"
                      "if os.path.exists(flag):\n    sys.exit(1)\nopen(flag, 'w').close()\n"
                      f"sys.stdout.buffer.write(open({str(tmp_path / 'ring.raw')!r}, 'rb').read())\n")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)


def heard(capsys):
    with pytest.raises(SystemExit):      # the card ran out, which is the end of the run
        wake_listener.main()
    return capsys.readouterr().out.split()


def test_p75_part_a_ringing_phone_is_reported_only_when_switched_on(listener, tmp_path, monkeypatch, capsys):  # noqa: F811
    ringing_card(tmp_path)
    monkeypatch.setenv("AGENT_FIND_PHONE", "1")
    assert heard(capsys).count("RING") == 1
    (tmp_path / "once").unlink()
    monkeypatch.setenv("AGENT_FIND_PHONE", "0")
    assert "RING" not in heard(capsys)

    lines = []
    monkeypatch.setattr(agent_service, "log", lines.append)
    monkeypatch.setattr(agent_service.BEARINGS, "samples", [(0.0, 40.0, False)])
    agent_service.Companion._read_listener(SimpleNamespace(), SimpleNamespace(stdout=["RING\n"]))
    assert lines == ["a phone seems to be ringing, sound at 40 degrees"]
