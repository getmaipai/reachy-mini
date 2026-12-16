"""The "Keep the host running" handover (decision 28): success, and every failure leaves the person with a running host."""

from __future__ import annotations

from maipai_bot_host.service_handover import handover


class Rig:
    def __init__(self, *, gone=True, install_ok=True, healthy_after=0):
        self.calls: list[str] = []
        self.gone, self.install_ok, self.healthy_after = gone, install_ok, healthy_after
        self.now = 0.0
        self.polls = 0

    def run(self) -> dict:
        def wait_gone():
            self.calls.append("wait")
            return self.gone

        def install():
            self.calls.append("install")
            return self.install_ok

        def healthy():
            self.polls += 1
            return self.healthy_after is not None and self.polls > self.healthy_after

        def sleep(seconds):
            self.now += seconds

        return handover(
            wait_gone=wait_gone,
            install=install,
            healthy=healthy,
            uninstall=lambda: self.calls.append("uninstall"),
            start_by_hand=lambda: self.calls.append("by hand"),
            clock=lambda: self.now,
            sleep=sleep,
        )


def test_the_button_route_needs_the_host_computer_a_confirm_and_a_service_that_is_not_installed(tmp_path):
    from maipai_body.settings_page import SettingsBackend

    backend = SettingsBackend()
    backend.language = "en"
    started: list[int] = []
    backend.service_state = lambda: {"can_install": True}
    backend.service_handover = lambda: started.append(1) or {"ok": True, "message": "Starting"}
    url = "/api/reachy-mini/service/keep-running"
    assert backend.route_post(url, {"confirm": True}, False)[0] == 403
    assert backend.route_post(url, {}, True)[0] == 400 and not started
    status, payload = backend.route_post(url, {"confirm": True}, True)
    assert status == 200 and payload["ok"] and started == [1]
    backend.service_state = lambda: {"can_install": False}
    assert backend.route_post(url, {"confirm": True}, True)[0] == 400 and started == [1], "an installed service is not installed twice"
