"""The sweep reaches the real range, a full empty sweep says one line, and Home's reply waits for a short sound instead of dropping."""
import math
import os
import sys
import threading
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import home_body  # noqa: E402
import home_client  # noqa: E402
import motion_gate  # noqa: E402
import speaker  # noqa: E402


def test_the_limits_come_from_the_real_ones_minus_a_margin():
    assert motion_gate.BODY_YAW_LIMIT_DEG == 160.0 - motion_gate.MARGIN_DEG
    assert motion_gate.HEAD_TO_BODY_LIMIT_DEG == 65.0 - motion_gate.MARGIN_DEG
    assert motion_gate.YAW_LIMIT_DEG == 170.0                    # a head angle past 180 wraps, so 180 less the margin
    assert motion_gate.YAW_LIMIT_DEG <= motion_gate.BODY_YAW_LIMIT_DEG + motion_gate.HEAD_TO_BODY_LIMIT_DEG
    assert home_client.TURN_LIMIT_DEG == motion_gate.YAW_LIMIT_DEG


def test_a_voice_directly_behind_is_turned_to():
    full = {"head_pose": {"yaw": 0.0}}
    assert home_client.head_target_deg({"speech_detected": True, "angle": math.pi / 2 - math.radians(165)}, full) == 165.0
    target = home_client.head_target_deg({"speech_detected": True, "angle": np.pi / 2 - np.radians(200)}, full)
    assert target == motion_gate.YAW_LIMIT_DEG                   # held to the limit, not 150


def test_the_body_never_goes_past_its_own_limit():
    assert home_body.body_target_deg(170.0) == motion_gate.BODY_YAW_LIMIT_DEG
    assert home_body.body_target_deg(-170.0) == -motion_gate.BODY_YAW_LIMIT_DEG
    assert home_body.body_target_deg(40.0) == 40.0


def test_the_sweep_reaches_behind_in_sixty_degree_segments():
    search = home_body.Search()
    search.begin(10.0, 100.0, None, "readings weak")
    yaws = []
    while (step := search.next(None)) is not None:
        yaws.append(step[0])
    assert max(abs(y) for y in yaws) == home_body.SWEEP_WIDE_DEG
    assert all(abs(b - a) <= 85.0 for a, b in zip(yaws[:-1], yaws[1:-1]))   # the arc; the last move is the way home
    assert yaws[-1] == 0.0


def test_the_line_comes_when_the_arc_is_covered_not_after_the_trip_home():
    search = home_body.Search()
    search.begin(0.0, 100.0, None, "readings weak")
    steps = list(search.steps)
    for _ in steps[:-1]:
        search.next(None)
        assert search.take_finished(100.0) is False
    search.next(None)                                            # the last step is the way home
    assert search.take_finished(100.0) is True


def test_every_scan_segment_goes_at_the_scan_speed_or_slower():
    for heard in (-60.0, 0.0, 60.0):
        search = home_body.Search()
        search.begin(heard, 100.0, None, "readings weak")
        at = heard
        for yaw, _ in search.steps:
            assert home_body.step_seconds(at, yaw) >= abs(yaw - at) / home_body.SCAN_DEG_PER_S - 1e-9
            at = yaw


def test_a_full_empty_sweep_says_one_line_once_a_minute():
    search = home_body.Search()
    search.begin(0.0, 100.0, None, "readings weak")
    assert search.take_finished(100.0) is False                  # still sweeping
    while search.next(None) is not None:
        pass
    assert search.take_finished(130.0) is True                   # nobody found
    assert search.take_finished(131.0) is False                  # said once
    search.begin(0.0, 140.0, None, "readings weak")
    while search.next(None) is not None:
        pass
    assert search.take_finished(150.0) is False                  # under 60 s since the last line
    search.begin(0.0, 170.0, None, "readings weak")
    while search.next(None) is not None:
        pass
    assert search.take_finished(200.0) is True


def test_a_face_found_means_no_line():
    search = home_body.Search()
    search.begin(0.0, 100.0, None, "readings weak")
    search.next(None)
    search.next((0.0, 0.0))
    assert search.take_finished(130.0) is False


def test_the_line_goes_through_the_speaker_owner_and_loses_to_home(tmp_path):
    spk = speaker.Speaker(path=str(tmp_path / "lease.json"))
    played = []
    wav = tmp_path / "line_cant_see_1.wav"
    wav.write_bytes(b"x")
    assert home_body.say_line(str(wav), lambda path, body, timeout=5: played.append(body["file"]), spk, seconds=0.0) is True
    assert played == [str(wav)]
    lease = spk.claim(speaker.HOME, 5.0, "home")
    assert home_body.say_line(str(wav), lambda *a, **k: played.append("again"), spk, seconds=0.0) is False
    assert played == [str(wav)]                                  # Home's turn was not mixed with
    lease.release()


class FakePlayer:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.written = []

    def take(self):
        return self.chunks.pop(0) if self.chunks else None

    def ahead_s(self):
        return 0.0

    def wrote(self, chunk):
        self.written.append(chunk)


class Sink:
    def __init__(self):
        self.data = []

    def write(self, data):
        self.data.append(data)

    def flush(self):
        pass


class FakeBody:
    def audio(self, chunk, play_at_ns):
        pass


def test_home_waits_for_a_short_sound_instead_of_dropping_the_reply(tmp_path):
    spk = speaker.Speaker(path=str(tmp_path / "lease.json"))
    other = spk.claim(speaker.OTHER, 5.0, "cue chime")
    threading.Timer(0.5, other.release).start()                  # a cue sound that ends in half a second
    sink = Sink()
    playback = type("P", (), {"stdin": sink})()
    stop = threading.Event()
    player = FakePlayer([np.ones(480, dtype=np.int16)])
    t = threading.Thread(target=home_client.HomeVoice._play, args=(player, playback, stop, FakeBody(), spk))
    t.start()
    deadline = time.monotonic() + 3.0
    while not player.written and time.monotonic() < deadline:
        time.sleep(0.02)
    stop.set()
    t.join(2)
    assert sink.data, "the reply block was dropped while a lower-priority sound played"
