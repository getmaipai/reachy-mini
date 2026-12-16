"""`reachy-mini service`, the health document, its page and its route, and the rotating log."""

from types import SimpleNamespace

from maipai_bot_host import health
from maipai_bot_host.supervisor import Supervisor, Worker


def _fake_run(log, returncode=0, stdout=""):
    def run(command, **kwargs):
        log.append(command)
        return SimpleNamespace(returncode=returncode, stdout=stdout, stderr="")
    return run


def _doc(failing=False):
    sup = Supervisor()
    sup.add(Worker("settings page", lambda: None, plain="the settings page", advice="Open it again in a minute."), start_now=False)
    sup.add(Worker("privacy", lambda: None, unit="unit-a", plain="the privacy loop"), start_now=False)
    for w in sup._workers.values():
        w.state = "failed" if failing else "ok"
        w.last_error = "port busy"
    return health.build_health(sup, connected=["unit-a"], paired={"unit-a": {"last_seen": 1700000000.0}, "unit-b": {"last_seen": 1700000100.0}}, started=0.0, names={"unit-a": "Kitchen"}, now=7200)
