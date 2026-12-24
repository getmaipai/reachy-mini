"""Home's announce command: the text is spoken in Home's voice for this robot, and the command is acknowledged."""
import agent_service
import announce
import speaker
from test_home_notify import companion


def test_announce_hands_the_text_to_the_speaker(monkeypatch):
    got = []
    monkeypatch.setattr(agent_service.announce, "run", lambda text, urgent, **kw: got.append((text, urgent)) or True)
    c = companion()
    c.home_command("announce", {"text": " The battery is low. ", "urgent": True})
    assert got == [("The battery is low.", True)] and c.home.woke == 0
    c.home_command("announce", {"text": "  "})
    assert len(got) == 1


class Spk:
    def __init__(self, free_after=0):
        self.tries, self.free_after, self.prios = 0, free_after, []

    def play(self, prio, name, fn, ttl=10):
        self.prios.append(prio)
        self.tries += 1
        if self.tries <= self.free_after:
            return False
        fn()
        return True


def run(urgent, spk, talking=lambda: False, fetch=lambda text: b"RIFFxxxx"):
    played, waits, lines = [], [], []
    ok = announce.say("Hello.", urgent, fetch=fetch, sound=lambda path, seconds: played.append(open(path, "rb").read()),
                      spk=spk, talking=talking, log=lines.append, sleep=waits.append)
    return ok, played, waits, lines


def test_it_waits_for_a_free_speaker_and_urgent_cuts_in():
    ok, played, waits, _ = run(False, Spk(free_after=2))
    assert ok and played == [b"RIFFxxxx"] and len(waits) == 2
    spk = Spk()
    run(True, spk)
    assert spk.prios == [speaker.CUT_IN]


def test_a_person_speaking_is_not_talked_over():
    said = iter([True, True, False])
    ok, played, waits, _ = run(False, Spk(), talking=lambda: next(said))
    assert ok and len(waits) == 2


def test_home_not_answering_is_said_in_the_log():
    def fail(text):
        raise OSError("no route")

    ok, played, _, lines = run(False, Spk(), fetch=fail)
    assert not ok and played == [] and "check that Home is on" in lines[-1]
