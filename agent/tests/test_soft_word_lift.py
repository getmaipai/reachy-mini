"""A quiet wake's head lift is not lost to the gate's gap (owner, 2026-12-28: woke "inside its shell, like it was half asleep")."""
import agent_service
import motion_gate

from test_soft_word_keeps_hearing import quiet_open


def setup(monkeypatch, refuse_first):
    comp, _, _ = quiet_open(monkeypatch)
    comp.app_running = True
    sent, later, refused = [], [], [refuse_first]

    def post(path, *a, **k):
        if path == "/api/motors/set_mode/enabled" and refused[0]:
            refused[0] = False
            raise motion_gate.MoveRefused("enable was sent 2 s ago.")
        sent.append(path)

    monkeypatch.setattr(agent_service, "post", post)
    monkeypatch.setattr(agent_service, "_later", lambda seconds, call: later.append((seconds, call)))
    return comp, sent, later


def test_a_refused_lift_is_sent_again_after_the_gap(monkeypatch):
    comp, sent, later = setup(monkeypatch, True)
    comp.soft_engaged()
    assert sent == [] and len(later) == 1 and later[0][0] >= motion_gate.MOTOR_GAP_S
    later[0][1]()
    assert sent == ["/api/motors/set_mode/enabled", "/api/move/play/wake_up"]


def test_engaged_twice_lifts_once(monkeypatch):
    comp, sent, later = setup(monkeypatch, False)
    comp.soft_engaged()                        # the name was heard
    comp.soft_engaged()                        # Home answered, 2 s later
    assert sent == ["/api/motors/set_mode/enabled", "/api/move/play/wake_up"] and later == []


def test_a_waiting_lift_does_not_run_after_the_conversation_closed(monkeypatch):
    comp, sent, later = setup(monkeypatch, True)
    comp.soft_engaged()
    comp.soft_dropped()
    later[0][1]()
    assert "/api/move/play/wake_up" not in sent
