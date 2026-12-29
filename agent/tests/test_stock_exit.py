"""Stock mode: the service returns once and is not started again in a loop; a crash still restarts it after a pause."""
import agent_service


def test_a_normal_return_ends_the_service_loop():
    calls = []
    agent_service.run_until_done(run=lambda: calls.append(1), pause=lambda s: calls.append("pause"))
    assert calls == [1]


def test_a_crash_restarts_the_process_instead_of_restarting_main(monkeypatch):
    monkeypatch.setattr(agent_service, "log", lambda msg: None)
    calls = []

    def run():
        calls.append("run")
        raise RuntimeError("boom")

    agent_service.run_until_done(run=run, pause=lambda s: calls.append(s),
                                 restart=lambda: calls.append("exec"))
    assert calls == ["run", 5, "exec"]
