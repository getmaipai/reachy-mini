"""The link watchdog's state machine, run with a fake clock, fake ping and fake commands."""
import link_watchdog
import os


class World:
    def __init__(self, gateway_up=True, brain_up=True):
        self.now = 0.0
        self.gateway_up, self.brain_up = gateway_up, brain_up
        self.commands, self.lines = [], []

    def dog(self, **kw):
        return link_watchdog.LinkWatchdog(
            clock=lambda: self.now, ping=lambda a: self.gateway_up if a == "192.0.2.1" else self.brain_up,
            gateway=lambda: "192.0.2.1", run=lambda argv: self.commands.append(argv) or 0, log=self.lines.append, **kw)

    def run_for(self, dog, seconds, step=30):
        end = self.now + seconds
        while self.now < end:
            dog.tick()
            self.now += step


def test_healthy_link_logs_each_check_and_runs_nothing():
    w = World()
    dog = w.dog(brain="192.0.2.9")
    w.run_for(dog, 300)
    assert w.commands == [] and len(w.lines) == 10 and "gateway=192.0.2.1:ok brain=ok" in w.lines[0]


def test_gateway_gone_for_120s_runs_reconnect_once():
    w = World(gateway_up=False)
    dog = w.dog()
    w.run_for(dog, 119)
    assert w.commands == []
    w.run_for(dog, 120)
    assert w.commands == [["nmcli", "device", "reconnect", "wlan0"]]


def test_still_down_after_another_120s_brings_up_the_fallback_then_stops():
    w = World(gateway_up=False)
    dog = w.dog(fallback="phone-hotspot")
    w.run_for(dog, 1200)
    assert w.commands == [["nmcli", "device", "reconnect", "wlan0"], ["nmcli", "connection", "up", "phone-hotspot"]]


def test_no_fallback_set_means_one_action_only_and_a_log_line():
    w = World(gateway_up=False)
    dog = w.dog()
    w.run_for(dog, 1200)
    assert len(w.commands) == 1 and any("no AGENT_WIFI_FALLBACK" in line for line in w.lines)


def test_recovery_stands_down_and_a_new_outage_waits_out_the_cooldown():
    w = World(gateway_up=False)
    dog = w.dog(cooldown_s=600)
    w.run_for(dog, 150)
    assert len(w.commands) == 1
    w.gateway_up = True
    w.run_for(dog, 60)
    assert any("recovered" in line and "standing down" in line for line in w.lines)
    w.gateway_up = False
    w.run_for(dog, 200)          # a new outage inside the cooldown: no second reconnect yet
    assert len(w.commands) == 1
    w.run_for(dog, 400)
    assert len(w.commands) == 2


def test_dry_run_logs_the_action_and_runs_nothing():
    w = World(gateway_up=False)
    dog = w.dog(dry=True)
    w.run_for(dog, 150)
    assert w.commands == [] and any("(dry run)" in line for line in w.lines)


def test_brain_down_alone_never_triggers_wifi_actions():
    w = World(brain_up=False)
    dog = w.dog(brain="192.0.2.9")
    w.run_for(dog, 600)
    assert w.commands == [] and any("brain=DOWN" in line for line in w.lines)


def test_brain_address_is_read_again_after_repoint(monkeypatch):
    w = World()
    monkeypatch.setenv("AGENT_BRAIN_ADDRESS", "192.0.2.9")
    seen = []
    dog = link_watchdog.LinkWatchdog(clock=lambda: 0, ping=lambda a: seen.append(a) or True,
                                     gateway=lambda: "192.0.2.1", log=lambda _: None, brain="")
    dog.tick()
    monkeypatch.setenv("AGENT_BRAIN_ADDRESS", "192.0.2.10")
    dog.tick()
    assert seen == ["192.0.2.1", "192.0.2.9", "192.0.2.1", "192.0.2.10"]
