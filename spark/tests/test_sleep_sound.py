"""The sleep sound is half volume in Home mode, nothing else changes."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import sleep_sound  # noqa: E402


class Daemon:
    def __init__(self, fail_volume=False):
        self.calls, self.fail_volume = [], fail_volume

    def post(self, path, body=None, timeout=5):
        if self.fail_volume and path.endswith("/volume/set"):
            raise OSError("down")
        self.calls.append((path, body))


def test_half_volume_for_the_sleep_move_then_restored():
    daemon, later = Daemon(), []
    sleep_sound.go_to_sleep(daemon.post, 100, 0.5, schedule=lambda s, fn: later.append((s, fn)))
    assert daemon.calls == [("/api/volume/set", {"volume": 50}), ("/api/move/play/goto_sleep", None)]
    assert later and later[0][0] == sleep_sound.SOUND_S
    later[0][1]()
    assert daemon.calls[-1] == ("/api/volume/set", {"volume": 100})


def test_a_gain_of_one_changes_nothing():
    daemon = Daemon()
    sleep_sound.go_to_sleep(daemon.post, 100, 1.0, schedule=lambda s, fn: (_ for _ in ()).throw(AssertionError("no restore needed")))
    assert daemon.calls == [("/api/move/play/goto_sleep", None)]


def test_the_gain_scales_the_configured_volume():
    daemon = Daemon()
    sleep_sound.go_to_sleep(daemon.post, 80, 0.5, schedule=lambda s, fn: None)
    assert daemon.calls[0] == ("/api/volume/set", {"volume": 40})


def test_it_still_sleeps_when_the_volume_cannot_be_set():
    daemon = Daemon(fail_volume=True)
    sleep_sound.go_to_sleep(daemon.post, 100, 0.5, schedule=lambda s, fn: None)
    assert daemon.calls == [("/api/move/play/goto_sleep", None)]


def test_a_bad_setting_falls_back_to_half():
    assert sleep_sound.clamp_gain("loud") == 0.5
    assert sleep_sound.clamp_gain(3) == 1.0
    assert sleep_sound.clamp_gain(-1) == 0.0
