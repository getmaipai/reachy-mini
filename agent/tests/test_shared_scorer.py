"""PERCEPT-41: who gets the head, a held face or a voice from elsewhere, is decided by the shared scorer, not by the agent."""
import head_control
import home_hold
from maipai_bot_host.presence import interest


def held(now=100.0):
    hold = home_hold.FaceHold()
    hold.see((0.0, 0.0), now)
    return head_control.HeadController(hold, lambda robot, manager, yaw, pitch, duration, **kw: (yaw, pitch), aim=(0.0, -8.0))


def test_the_shared_scorer_is_asked(monkeypatch):
    asked = []
    real = interest.InterestScorer.step
    monkeypatch.setattr(interest.InterestScorer, "step", lambda self, now, c: asked.append([x.id for x in c]) or real(self, now, c))
    held().refusal("voice clear", 100.5, 60.0)
    assert asked == [["face"], ["face", "voice"]]


def test_someone_clearly_addressing_the_robot_wins_and_a_stray_sound_does_not():
    assert held().refusal("voice clear", 100.5, 60.0) is None
    assert held().refusal("voice", 100.5, 60.0) == "holding a face"
    assert held().refusal("voice clear", 100.5, 10.0) == "holding a face"
