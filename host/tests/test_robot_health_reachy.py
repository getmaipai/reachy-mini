"""Health reads the real robot through the shared reader, over the same ssh runner as the rest of the dashboard."""

from maipai_body.reachy_dashboard.robot_kit import KitRobot

OUT = "::temp\ntemp=56.0'C\n::service reachy-mini-daemon.service\nactive\n::process MaiPai robot software\n::log kit x\ncould not reach Home\n"


def test_health_reads_the_robot_once_and_caches_it():
    sent = []

    def run(command, stdin=None):
        sent.append(command)
        return 0, OUT, ""

    kit = KitRobot("robot.example.com", runner=run)
    checks, events = kit.health()
    kit.health()
    assert len(sent) == 1
    assert "reachy-mini-daemon.service" in sent[0] and "kit.log" in sent[0] and "home.log" in sent[0]
    assert {c["name"]: c["state"] for c in checks}["MaiPai robot software"] == "failed"
    assert events and events[0]["source"] == "kit"


def test_an_unreachable_robot_is_a_failed_check():
    kit = KitRobot("robot.example.com", runner=lambda command, stdin=None: (255, "", "no route"))
    checks, events = kit.health()
    assert checks[0]["state"] == "failed" and checks[0]["advice"] and events == []
