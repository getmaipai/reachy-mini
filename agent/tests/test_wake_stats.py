"""Honest hourly counters for the wake word: uptime, wakes, near misses, word to ready. No audio and no words are kept."""


def test_the_service_says_why_a_listener_died_and_comes_back_in_seconds(monkeypatch, tmp_path):
    import agent_service
    monkeypatch.setattr(agent_service, "KIT", str(tmp_path))
    (tmp_path / "wake.log").write_text("12:00:00 near miss 0.40\nImportError: cannot import name 'onnx_wake'\n")
    assert "onnx_wake" in agent_service.listener_death_reason()

    class Dead:
        def poll(self):
            return 1

    logged = []
    monkeypatch.setattr(agent_service, "log", logged.append)
    comp = object.__new__(agent_service.Companion)
    comp.listener, comp.listener_retry_at, comp.listener_began, comp.listener_fails = Dead(), 0.0, agent_service.time.monotonic(), 0
    comp.start_listener()
    assert "onnx_wake" in logged[-1] and "retrying in 3 s" in logged[-1]
    assert comp.listener_retry_at - agent_service.time.time() < 4


def _comp(monkeypatch, cooldown, app_running=False):
    import agent_service
    logged, ran = [], []
    monkeypatch.setattr(agent_service, "log", logged.append)
    monkeypatch.setattr(agent_service, "SOFT_WORD_MODE", "on")      # the name head route; the words route has its own tests
    comp = object.__new__(agent_service.Companion)
    comp.name_q = agent_service.queue.Queue()
    comp.cooldown, comp.app_running = cooldown, app_running
    monkeypatch.setattr(comp, "_run", lambda fn, *a: ran.append(a))
    return comp, logged, ran


def test_a_name_inside_the_cooldown_is_logged_and_counted_not_dropped_silently(monkeypatch):
    comp, logged, ran = _comp(monkeypatch, cooldown=110.0)
    comp.name_q.put("NAME 0.81")
    comp.take_names(100.0, waiting=True)
    assert ran == [] and any("0.81" in m and "10 s too soon" in m for m in logged)
    assert comp.stats().dropped == {("name", "cooldown"): 1}


def test_a_name_in_an_open_conversation_is_counted_and_a_name_when_free_is_acted_on(monkeypatch):
    comp, logged, ran = _comp(monkeypatch, cooldown=0.0, app_running=True)
    comp.name_q.put("NAME 0.70")
    comp.take_names(100.0, waiting=True)
    assert ran == [] and comp.stats().dropped == {("name", "conversation"): 1}
    comp.app_running = False
    comp.name_q.put("NAME 0.90")
    comp.take_names(100.0, waiting=True)
    assert ran == [("NAME 0.90",)]
