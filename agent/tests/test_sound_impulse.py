"""A clap, a door or a laugh is a sudden loud burst. The microphone array's direction register holds its last value unless its own
speech detector fires, so a clap has no fresh bearing: the robot glances toward the sound and comes back when it has one, and startles
(a small look up and back, no direction) when it does not. Recorded readings drive the real decision path."""
import math

import home_client
import home_gestures


class Body(home_client.BodyFeatures):
    def __init__(self):
        super().__init__(enabled=True)
        self.sent = []

    def command(self, item):
        self.sent.append(item)
        return True

    def send_turn(self, target, now, clear=False):
        self.sent.append({"command": "turn_to", "yaw": target})


def full(yaw_deg=0.0):
    return {"head_pose": {"yaw": math.radians(yaw_deg), "pitch": 0.0, "roll": 0.0}}


def doa(angle, speech=False):
    return {"angle": angle, "speech_detected": speech}


HELD = math.radians(76)       # the register's last value from some earlier speech, as read on the robot (1.3264 rad)
LEFT = math.radians(20)


def feed(mic, start, seconds, rms, step=0.05):
    t = start
    while t < start + seconds:
        mic.update([rms] * 160, t)
        t += step
    return t


def quiet_mic():
    mic = home_client.MicActivity()
    feed(mic, 0.0, 10.0, 40.0)
    return mic


def test_a_short_loud_burst_is_one_impulse_reported_after_it_ends():
    mic = quiet_mic()
    mic.update([6000] * 160, 10.0)
    assert mic.take_impulse(10.1) is False        # still ringing
    assert mic.take_impulse(10.6) is True         # over: one sudden sound
    assert mic.take_impulse(10.7) is False        # reported once


def test_speech_is_never_an_impulse():
    mic = quiet_mic()
    feed(mic, 10.0, 2.0, 3000.0)                  # two seconds of talking
    assert mic.take_impulse(12.6) is False


def test_a_constant_hum_is_never_an_impulse():
    mic = home_client.MicActivity()
    feed(mic, 0.0, 30.0, 300.0)
    assert mic.take_impulse(31.0) is False


def test_a_clap_with_a_held_bearing_startles_without_a_direction():
    body = Body()
    body.on_poll(1.0, doa(HELD), full(), False, False, loud=False)
    body.on_poll(10.1, doa(HELD), full(), False, False, loud=True)       # the clap, angle unchanged
    body.on_poll(10.6, doa(HELD), full(), False, False, loud=False, impulse=True)
    assert body.sent == [{"command": "startle"}]


def test_a_clap_with_a_fresh_bearing_glances_toward_it_and_returns():
    body = Body()
    body.on_poll(10.0, doa(HELD), full(), False, False, loud=False)
    body.on_poll(10.1, doa(LEFT), full(), False, False, loud=True)       # the register moved with the clap
    body.on_poll(10.6, doa(LEFT), full(), False, False, loud=False, impulse=True)
    assert len(body.sent) == 1 and body.sent[0]["command"] == "sound" and body.sent[0]["yaw_deg"] > 30   # a glance (the body returns), never a turn that stays


def test_no_second_reaction_within_the_gap_and_none_while_the_head_moves():
    body = Body()
    body.on_poll(1.0, doa(HELD), full(), False, False, loud=False)
    body.on_poll(10.1, doa(HELD), full(), False, False, loud=True)
    body.on_poll(10.6, doa(HELD), full(), False, False, loud=False, impulse=True)
    body.on_poll(12.0, doa(HELD), full(), False, False, loud=True)
    body.on_poll(12.5, doa(HELD), full(), False, False, loud=False, impulse=True)
    assert len(body.sent) == 1
    moving = Body()
    moving.on_poll(1.0, doa(HELD), full(0.0), False, False, loud=False)
    moving.on_poll(10.0, doa(HELD), full(0.0), False, False, loud=False)
    moving.on_poll(10.1, doa(HELD), full(30.0), False, False, loud=True)            # the motors are the sound
    moving.on_poll(10.6, doa(HELD), full(30.0), False, False, loud=False, impulse=True)
    assert moving.sent == []


def test_speech_in_the_same_poll_is_left_to_the_voice_turn():
    body = Body()
    body.on_poll(10.6, doa(LEFT, speech=True), full(), True, False, loud=False, impulse=True)
    assert [c for c in body.sent if c["command"] in ("startle", "sound")] == []


def test_the_log_counts_reactions_and_names_why_not(capsys):
    body = Body()
    body.on_poll(1.0, doa(HELD), full(), False, False, loud=False)
    body.on_poll(10.1, doa(HELD), full(), False, False, loud=True)
    body.on_poll(10.6, doa(HELD), full(), False, False, loud=False, impulse=True)
    body.on_poll(12.0, doa(HELD), full(), False, False, loud=True)
    body.on_poll(12.5, doa(HELD), full(), False, False, loud=False, impulse=True)
    err = capsys.readouterr().err
    assert "sound: startle (no bearing: the direction reading was a held value)" in err
    assert "sound: sudden but no reaction, too soon after the last one" in err


def test_the_loud_but_no_glance_line_is_gone(capsys):
    body = Body()
    body.on_poll(1.0, doa(HELD), full(), False, False, loud=False)
    body.on_poll(10.0, doa(HELD), full(), False, False, loud=True)         # speech onsets and hum also reach here: no line each
    assert body.sent == [] and "loud but no glance" not in capsys.readouterr().err


def test_the_startle_is_a_small_look_up_and_back_with_no_turn():
    cues = home_gestures.CueRunner()
    assert cues.startle((12.0, 0.0), 100.0) is None
    first, second = cues.steps
    assert first[1][0] == "head" and first[1][1] == 12.0 and first[1][2] < 0.0        # up, same yaw
    assert second[1][1] == 12.0 and second[1][2] == 0.0 and second[0] > first[0]      # back
    assert cues.kind == "startle"
    assert cues.startle((12.0, 0.0), 100.5) == "busy"


def test_the_body_reads_a_startle_line():
    import home_body
    assert home_body.cue_command({"command": "startle"}) == ("cue", "startle", None)


class Owner:
    aim = (0.0, 0.0)

    def run(self, source, action, now=None, change_deg=0.0):
        self.last = source
        return (0.0, 0.0)


def test_every_cue_names_itself_in_the_log_with_what_asked_for_it(capsys, monkeypatch):
    import home_body
    monkeypatch.setattr(home_gestures, "perform", lambda step, robot, manager: (0.0, 0.0))
    for why in ("wave", "smile", "ponder"):
        cues = home_gestures.CueRunner()
        assert cues.greet((0.0, 0.0), 100.0, why=why) is None
        home_body.run_due_cues(cues, Owner(), None, None, 100.0)
    cues = home_gestures.CueRunner()
    cues.startle((0.0, 0.0), 100.0)
    owner = Owner()
    home_body.run_due_cues(cues, owner, None, None, 100.0)
    err = capsys.readouterr().err
    for line in ("cue: greet (wave)", "cue: greet (smile)", "cue: greet (ponder)", "cue: startle"):
        assert line in err
    assert owner.last == "sound"          # a held face refuses a startle as it refuses a glance


def test_a_cue_logs_once_with_its_own_cause_not_the_last_ones(capsys, monkeypatch):
    import home_body
    monkeypatch.setattr(home_gestures, "perform", lambda step, robot, manager: (0.0, 0.0))
    cues = home_gestures.CueRunner()
    cues.greet((0.0, 0.0), 100.0, why="ponder")
    home_body.run_due_cues(cues, Owner(), None, None, 100.0)
    home_body.run_due_cues(cues, Owner(), None, None, 101.0)           # the step back is not a second cue
    assert cues.start("sound", 40.0, (0.0, 0.0), 120.0) is None
    home_body.run_due_cues(cues, Owner(), None, None, 120.0)
    home_body.run_due_cues(cues, Owner(), None, None, 125.0)
    lines = [line.split(" ", 1)[1] for line in capsys.readouterr().err.splitlines() if "cue:" in line]
    assert lines == ["cue: greet (ponder) ran", "cue: sound ran"]


def test_every_loud_burst_reports_peak_floor_rise_and_why(capsys):
    mic = quiet_mic()
    for t, rms in ((10.00, 600.0), (10.05, 6000.0), (10.10, 2000.0)):      # rises in 0.05 s
        mic.update([rms] * 160, t)
    burst = mic.take_burst(10.6)
    assert burst["impulse"] is True and burst["peak"] == 6000.0 and burst["floor"] < 100 and round(burst["rise_s"], 2) == 0.05
    assert mic.take_burst(10.7) is None
    talk = quiet_mic()
    feed(talk, 10.0, 2.0, 3000.0)
    burst = talk.take_burst(12.6)
    assert burst["impulse"] is False and "longer than" in burst["why"]
    hum = quiet_mic()
    hum.update([700] * 160, 10.0)
    assert hum.take_burst(10.6)["why"].startswith("too quiet")


def test_the_burst_line_says_bearing_and_decision_and_is_rate_limited(capsys):
    body = Body()
    body.on_poll(1.0, doa(HELD), full(), False, False, loud=False)
    body.on_poll(10.1, doa(HELD), full(), False, False, loud=True)
    burst = {"peak": 6000.0, "floor": 40.0, "rise_s": 0.05, "length_s": 0.1, "impulse": True, "why": ""}
    body.on_poll(10.6, doa(HELD), full(), False, False, loud=False, impulse=True, burst=burst)
    quiet = dict(burst, impulse=False, why="longer than 0.8 s (talk or a machine)")
    body.on_poll(11.0, doa(HELD), full(), False, False, loud=False, burst=quiet)       # inside 2 s: not logged
    body.on_poll(13.0, doa(HELD), full(), False, False, loud=False, burst=quiet)
    lines = [line for line in capsys.readouterr().err.splitlines() if line.startswith("sound: burst")]
    assert len(lines) == 2
    assert "peak=6000" in lines[0] and "floor=40" in lines[0] and "rise=0.05" in lines[0] and "bearing=held" in lines[0] and "startle" in lines[0]
    assert "no reaction" in lines[1] and "longer than 0.8 s" in lines[1]
