"""Replay of the 2026-12-15 incident: ten motor off/on cycles in 40 s and a carry line during Home's speech."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import handling_watch  # noqa: E402
import motion_gate  # noqa: E402
import speaker  # noqa: E402


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


class Report:
    def __init__(self, on, holding=False):
        self.motors_on, self.holding, self.fallen, self.ask_for_help = on, holding, False, False
        self.motion = self.posture = None


def test_ten_cycles_in_forty_seconds_send_no_more_than_the_gate_allows(tmp_path, monkeypatch):
    monkeypatch.setattr(handling_watch, "FLAG", str(tmp_path / "flag"))
    clock, sent = Clock(), []
    flag = lambda: (tmp_path / "flag").exists()
    gate = motion_gate.Gate(lambda path, body, timeout: sent.append((clock.t, path)) or {}, blocked=flag, clock=clock)
    spk = speaker.Speaker(str(tmp_path / "lease.json"), clock=clock, pid_alive=lambda p: True)
    voices = []
    home = spk.claim(speaker.HOME, 120, "home")                                # Home is speaking the whole time
    actions = handling_watch.HandlingActions(lambda path: gate.call(path), lambda clip: spk.play(speaker.OTHER, clip, lambda: voices.append(clip), ttl=5),
                                             lambda m: None, "clips", clock=clock, busy=spk.busy)
    for _ in range(10):
        actions.apply(Report(False, holding=True), "enabled")
        clock.t += 2
        actions.apply(Report(True), "enabled")
        clock.t += 2
    assert voices == []                                                        # the carry line never mixed with Home
    wakes = [t for t, p in sent if p.endswith("wake_up")]
    enables = [t for t, p in sent if p.endswith("enabled")]
    for series in (wakes, enables):
        assert all(b - a >= motion_gate.MOTOR_GAP_S for a, b in zip(series, series[1:]))
    assert len(wakes) <= 4                                                     # not ten
    home.release()
