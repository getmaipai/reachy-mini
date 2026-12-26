"""capture_tcpdump never leaves tcpdump running: it would write the capture file until the disk is full."""

from __future__ import annotations

import subprocess

import pytest

from maipai_body.measure.netcapture import capture_tcpdump


class _Proc:
    def __init__(self, hang: bool = False) -> None:
        self.hang, self.signals, self.killed = hang, [], False

    def send_signal(self, sig) -> None:
        self.signals.append(sig)

    def wait(self, timeout=None):
        if self.hang and not self.killed:
            raise subprocess.TimeoutExpired("tcpdump", timeout)
        return 0

    def kill(self) -> None:
        self.killed = True


def test_tcpdump_is_killed_when_it_ignores_the_stop_signal(tmp_path):
    proc = _Proc(hang=True)
    capture_tcpdump("wlan0", tmp_path / "a.pcap", seconds=0, popen=lambda *a, **k: proc, sleep=lambda s: None)
    assert proc.signals and proc.killed


def test_tcpdump_is_stopped_when_the_wait_is_interrupted(tmp_path):
    proc = _Proc()

    def interrupted(_seconds: float) -> None:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        capture_tcpdump("wlan0", tmp_path / "a.pcap", seconds=5, popen=lambda *a, **k: proc, sleep=interrupted)
    assert proc.signals
