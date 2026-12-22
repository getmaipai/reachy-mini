"""The robot wires the shared turn clock to Home's states: a thinking motion while no sound comes, a quiet end, a wait record (2026-12-22)."""
import home_client


class Proc:
    def poll(self):
        return None

    def terminate(self):
        pass

    def wait(self, *_, **__):
        return 0

    def kill(self):
        pass


def body():
    sent = []
    features = home_client.BodyFeatures(enabled=False)
    features.proc = Proc()
    features._command = lambda value, why=None: sent.append((value, why))
    features._enqueue = lambda line: None
    return features, sent


def test_thinking_starts_the_clock_and_a_slow_home_gets_a_thinking_motion_then_a_quiet_end(capsys):
    features, sent = body()
    features.state("thinking", now=100.0)
    assert features.turn_clock.waiting
    features.turn_clock.tick(103.0)
    features.turn_clock.tick(109.0)
    features.turn_clock.tick(126.0)
    commands = [value for value, _ in sent]
    assert commands.count("ponder") == 2 and ("listen_off", "no answer from Home for 25 s") in sent
    features.state("listening", now=127.0)
    assert not features.turn_clock.waiting
    assert "waited" in capsys.readouterr().err


def test_the_first_sound_ends_the_wait_and_nothing_more_moves():
    features, sent = body()
    features.state("thinking", now=0.0)
    features.state("speaking", now=1.0)
    assert not features.turn_clock.waiting
    before = len(sent)
    features.turn_clock.tick(60.0)
    assert len(sent) == before


def test_ending_the_session_closes_the_wait():
    features, _ = body()
    features.state("thinking")
    features.sleep()
    assert not features.turn_clock.waiting
