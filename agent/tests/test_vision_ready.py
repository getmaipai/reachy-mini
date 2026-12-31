import threading

import vision_ready


class Picture:
    def __init__(self, mean):
        self._mean = mean

    def __getitem__(self, _):
        return self

    def mean(self):
        return self._mean


def test_blinks_until_the_camera_is_lit_and_settled(monkeypatch, tmp_path):
    monkeypatch.setattr(vision_ready, "ASK", str(tmp_path / "ask"))
    monkeypatch.setattr(vision_ready, "CLEAR", str(tmp_path / "clear"))
    waking = vision_ready.Waking(0.0)
    assert waking.blink(0.0) and not waking.blink(0.5) and waking.blink(1.0)
    stopping, seen = threading.Event(), []
    means = iter([None, 33, 60, 90, 92])            # no picture, black, still brightening, then settled

    def get_frame():
        seen.append(waking.done(1.0))
        mean = next(means, None)
        return None if mean is None else Picture(mean)

    threading.Timer(0.5, stopping.set).start()     # once answered, the helper reads no more pictures
    vision_ready.watch(get_frame, stopping, 45, pause=0.001)
    assert waking.done(1.0)
    assert seen[:5] == [False] * 5                  # not clear before the fifth picture


def test_gives_up_in_a_dark_room(monkeypatch, tmp_path):
    monkeypatch.setattr(vision_ready, "ASK", str(tmp_path / "ask"))
    monkeypatch.setattr(vision_ready, "CLEAR", str(tmp_path / "clear"))
    waking = vision_ready.Waking(0.0)
    assert not waking.done(14.0) and waking.done(15.0)
