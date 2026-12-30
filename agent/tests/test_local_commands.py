"""With MaiPai Home away and AGENT_LOCAL_COMMANDS=1, a wake listens on the robot for a few fixed commands."""
import datetime

import clip_rules
import sys

import local_commands
from test_home_outage import DOWN, rig
from test_line_variants import BUNDLED


class Rig:
    def __init__(self, volume=60, now=1000.0, wall=None):
        self.volume, self.now = volume, now
        self.wall = wall or datetime.datetime(2026, 5, 1, 14, 5).timestamp()
        self.commands = local_commands.LocalCommands(get_volume=lambda: self.volume, set_volume=self.set,
                                                     clock=lambda: self.now, wall_clock=lambda: self.wall)

    def set(self, level):
        self.volume = level


def test_the_time_is_said_from_the_robots_own_clock():
    name, clips = Rig().commands.handle("what time is it")
    assert (name, clips) == ("time", ["cmd.time_prefix", "char.1", "char.4", "char.0", "char.5"])


def test_volume_goes_up_and_down():
    rig_ = Rig()
    assert rig_.commands.handle("louder")[1] == ["cmd.louder"] and rig_.volume == 70
    assert rig_.commands.handle("quieter")[1] == ["cmd.quieter"] and rig_.volume == 60


def test_a_timer_runs_five_minutes_and_rings_once():
    rig_ = Rig()
    assert rig_.commands.handle("timer") == ("timer", ["cmd.timer_set"])
    assert not rig_.commands.timer_due()
    rig_.now += 301
    assert rig_.commands.timer_due() and not rig_.commands.timer_due()


def test_phrases_off_the_list_do_nothing():
    for heard in ("turn on the lights", "", None, "listen again", "stop listening"):
        assert Rig().commands.handle(heard) is None


def test_every_line_a_command_can_say_is_recorded():
    pack = clip_rules.load_pack(BUNDLED)
    rig_ = Rig()
    wanted = {"cmd.timer_done", "cmd.time_prefix"} | {f"char.{d}" for d in range(10)}
    for heard in ("stop", "louder", "quieter", "timer", "are you connected"):
        wanted |= set(rig_.commands.handle(heard)[1])
    assert wanted <= set(pack)


class FakeLocal:
    def __init__(self, heard=None, due=False):
        self.heard, self.due, self.handled = heard, due, []
        self.loaded = False

    def warm(self):
        self.loaded = True

    def close(self):
        self.loaded = False

    def listen(self):
        return self.heard

    def handle(self, heard):
        self.handled.append(heard)
        return {"what time is it": ("time", ["cmd.time_prefix"]), "stop": ("stop", ["cmd.stopped"])}.get(heard)

    def timer_due(self):
        due, self.due = self.due, False
        return due


def away(monkeypatch, local):
    service, clock = rig(monkeypatch)
    service.local = local
    service.said_lines = []
    monkeypatch.setattr(service, "say_clips", service.said_lines.extend)
    service.home_status("away")
    return service, clock


def test_a_wake_while_home_is_away_listens_on_the_robot(monkeypatch):
    service, clock = away(monkeypatch, FakeLocal("what time is it"))
    service._wake_and_chat("wake word")
    assert service.home.said == []                                 # Home is not tried for the command
    assert service.said_lines == ["brain.lost", "cmd.time_prefix"]   # told first, once, then the answer
    assert service.reconnecting()                                  # still trying in the background


def test_nothing_heard_says_it_is_still_trying(monkeypatch):
    service, clock = away(monkeypatch, FakeLocal(None))
    service._wake_and_chat("wake word")
    service._wake_and_chat("wake word")
    assert service.said_lines == ["brain.lost", "brain.retry"]     # one line per try: told, then still trying


def test_stop_lies_the_robot_down(monkeypatch):
    service, clock = away(monkeypatch, FakeLocal("stop"))
    service._wake_and_chat("wake word")
    assert "sleep" in service.home.said and not service.reconnecting()


def test_a_home_wake_goes_to_home_once_it_is_back(monkeypatch):
    service, clock = away(monkeypatch, FakeLocal("stop"))
    service.home_status("back")
    service._wake_and_chat("wake word")
    assert service.home.said == ["wake"]


def test_with_the_switch_off_the_wake_goes_to_home_as_before(monkeypatch):
    service, clock = away(monkeypatch, None)
    service._wake_and_chat("wake word")
    assert service.home.said == ["wake"]


def test_a_finished_timer_rings_even_while_asleep(monkeypatch):
    service, clock = away(monkeypatch, FakeLocal(due=True))
    service.tick(1000.0, True, False, False)
    assert "cmd.timer_done" in service.said_lines


def test_the_keyword_list_leaves_out_the_lines_the_model_cannot_tokenize(tmp_path):
    shared = tmp_path / "shared.txt"
    shared.write_text("A @stop\nB @listen_again\nC @stop_listening\nD @timer\n", encoding="utf-8")
    assert local_commands.keywords_file(shared, tmp_path).read_text(encoding="utf-8") == "A @stop\nD @timer\n"


FAKE_LISTENER = 'import sys\nprint("READY", flush=True)\nfor _ in sys.stdin:\n    print("HEARD stop", flush=True)\n'


def listener(tmp_path, source=FAKE_LISTENER):
    script = tmp_path / "listener.py"
    script.write_text(source)
    commands = local_commands.LocalCommands(get_volume=lambda: 50, set_volume=lambda v: None)
    commands.argv = [sys.executable, str(script)]
    return commands


def test_one_loaded_listener_answers_every_wake_and_is_closed_when_home_is_back(tmp_path):
    commands = listener(tmp_path)
    commands.warm()
    first = commands._listener
    assert commands.listen() == "stop" and commands.listen() == "stop"
    assert commands._listener is first
    commands.close()
    assert first.poll() is not None and commands._listener is None


def test_a_listener_that_died_says_nothing_and_is_started_again(tmp_path):
    commands = listener(tmp_path, "raise SystemExit(1)\n")
    commands.warm()
    commands._listener.wait()
    assert commands.listen() is None


def test_the_listener_is_loaded_while_home_is_away_only(monkeypatch):
    local = FakeLocal()
    service, clock = away(monkeypatch, local)
    assert local.loaded
    service.home_status("back")
    assert not local.loaded


def test_the_time_is_told_in_the_set_timezone():
    moment = datetime.datetime(2026, 5, 1, 18, 5, tzinfo=datetime.timezone.utc).timestamp()
    commands = local_commands.LocalCommands(get_volume=lambda: 50, set_volume=lambda v: None, wall_clock=lambda: moment,
                                            timezone="America/New_York")
    assert commands.handle("what time is it")[1] == ["cmd.time_prefix", "char.1", "char.4", "char.0", "char.5"]
