from maipai_body.reachy_dashboard import _get_route, _post_route, usage_settings


class Handler:
    def __init__(self):
        self.result = None
    def _json(self, status, payload):
        self.result = (status, payload)
    def _local_admin(self):
        return True
    def _error(self, status, message):
        self.result = (status, {"error": message})


def test_status_reads_fake_robot_choice_and_environment_override():
    usage_settings.set_backend(usage_settings.FakeTelemetryBackend(enabled=True))
    handler = Handler()
    assert usage_settings.get_route(handler, "/api/telemetry")
    assert handler.result == (200, {"enabled": True, "disabled_by_env": False})


def test_public_dashboard_routes_reveal_actual_robot_choice():
    usage_settings.set_backend(usage_settings.FakeTelemetryBackend(enabled=True))
    handler = Handler()
    assert _get_route(handler, "/api/telemetry")
    assert handler.result == (200, {"enabled": True, "disabled_by_env": False})


def test_public_dashboard_route_switches_fake_robot_choice():
    usage_settings.set_backend(usage_settings.FakeTelemetryBackend())
    handler = Handler()
    assert _post_route(handler, "/api/telemetry", {"enabled": True})
    assert handler.result == (200, {"enabled": True, "disabled_by_env": False})


def test_switch_changes_fake_robot_choice():
    usage_settings.set_backend(usage_settings.FakeTelemetryBackend())
    handler = Handler()
    assert usage_settings.post_route(handler, "/api/telemetry", {"enabled": True})
    assert handler.result == (200, {"enabled": True, "disabled_by_env": False})
    handler = Handler()
    usage_settings.get_route(handler, "/api/telemetry")
    assert handler.result[1]["enabled"] is True


def test_bad_choice_is_rejected_and_unknown_route_is_untouched():
    usage_settings.set_backend(usage_settings.FakeTelemetryBackend())
    handler = Handler()
    assert usage_settings.post_route(handler, "/api/telemetry", {"enabled": "yes"})
    assert handler.result[0] == 400
    assert not usage_settings.get_route(handler, "/other")


def test_telemetry_api_is_explicitly_local_admin_only():
    from maipai_body.reachy_dashboard import _get_route, _post_route

    class Peer(Handler):
        def _local_admin(self):
            return False
        def _error(self, status, message):
            self.result = (status, {"error": message})

    handler = Peer()
    assert _get_route(handler, "/api/telemetry")
    assert handler.result[0] == 403
    handler = Peer()
    assert _post_route(handler, "/api/telemetry", {"enabled": True})
    assert handler.result[0] == 403
