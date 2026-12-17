"""The volume hold: monotonic intervals, one 120 s hold per wake, resets logged, voice changes respected."""
import agent_service


class Clock:
    """A fake monotonic clock that sleep() advances."""

    def __init__(self):
        self.now = 1000.0

    def clock(self):
        return self.now

    def sleep(self, secs):
        self.now += secs


def run(volume_script, **kw):
    clk = Clock()
    state = {"vol": 62, "sets": [], "notes": []}

    def get():
        t = clk.now - 1000.0
        for at, value in volume_script:   # outside resets at scripted times
            if t >= at and state.get("applied", -1) < at:
                state["applied"] = at
                state["vol"] = value
        return state["vol"]

    def put(v):
        state["vol"] = v
        state["sets"].append(round(clk.now - 1000.0))

    result = agent_service.hold_volume(get, put, 100, clock=clk.clock, sleep=clk.sleep, note=state["notes"].append, **kw)
    return result, state, clk


def test_sets_once_then_holds_for_120_seconds():
    result, state, clk = run([], delay=20)
    assert result == "done"
    assert state["vol"] == 100 and state["sets"] == [20]       # set once; the first interval after the delay
    assert 140 <= clk.now - 1000.0 <= 142                      # 20 s delay + 120 s hold


def test_a_reset_in_the_hold_is_set_back_within_one_interval():
    result, state, _ = run([(50, 62)], delay=20)
    assert state["vol"] == 100
    assert state["sets"][0] == 20 and 50 <= state["sets"][1] <= 52
    assert any("was 62" in n for n in state["notes"])


def test_a_value_other_than_62_is_also_set_back():
    result, state, _ = run([(60, 75)], delay=0)
    assert state["sets"][-1] >= 60 and state["vol"] == 100


def test_a_voice_change_ends_the_hold():
    flag = {"at": -1.0}
    clk = Clock()
    sets = []

    def put(v):
        sets.append(v)
        if len(sets) == 1:
            flag["at"] = clk.now + 5   # the person says "quieter" a few seconds in

    result = agent_service.hold_volume(lambda: 62, put, 100, clock=clk.clock, sleep=clk.sleep, delay=0,
                                     voice_at=lambda: flag["at"] if clk.now >= flag["at"] else -1.0)
    assert result == "voice" and len(sets) <= 7 and clk.now < 1020


def test_a_newer_wake_supersedes_the_hold():
    clk = Clock()
    gen = {"n": 1}
    sets = []

    def put(v):
        sets.append(v)
        gen["n"] = 2   # a second wake starts its own hold

    result = agent_service.hold_volume(lambda: 62, put, 100, clock=clk.clock, sleep=clk.sleep, delay=0,
                                     generation=lambda: gen["n"], expected=1)
    assert result == "superseded" and len(sets) == 1


def test_a_wall_clock_jump_does_not_end_the_hold(monkeypatch):
    """Only the monotonic clock counts: time.time() jumping forward must not cut the hold short."""
    import time as real_time
    monkeypatch.setattr(real_time, "time", lambda: 1e12)
    result, state, _ = run([(100, 62)], delay=0)
    assert state["sets"][-1] >= 100
