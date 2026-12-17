"""The kit service hands the body agent real callables: looks queue for the main loop, unknown names are refused, wake events record."""
import agent_service


class Eyes:
    ok = True


def test_agent_looks_queue_and_unknown_is_refused(monkeypatch, tmp_path):
    monkeypatch.setenv("MAIPAI_REACHY_HUB_ADDRESS", "192.0.2.20")
    monkeypatch.delenv("MAIPAI_REACHY_ADMIN_ADDRESSES", raising=False)  # the owner's shell sets it for deploys; the test must not inherit it
    import agent_api

    class FakeServer:
        server_address = ("127.0.0.1", 0)

        def serve_forever(self):
            pass

    monkeypatch.setattr(agent_api, "make_server", lambda *a, **k: FakeServer())
    monkeypatch.setattr(agent_service, "log", lambda *a: None)
    agent_service.start_agent(Eyes(), {})
    a = agent_service.AGENT_OBJ
    assert a.allowed == {"127.0.0.1", "192.0.2.20"}
    assert a.handle("192.0.2.20", "POST", "/look", b'{"name":"happy"}')[0] == 200
    assert agent_service.AGENT_LOOKS.get_nowait() == "happy"
    assert a.handle("192.0.2.20", "POST", "/look", b'{"name":"nonsense"}')[0] == 409
    assert a.handle("192.0.2.20", "POST", "/clip", b'{"name":"lost-link"}')[0] == 409
    assert a.handle("192.0.2.20", "GET", "/health")[1]["eyes"] is True
