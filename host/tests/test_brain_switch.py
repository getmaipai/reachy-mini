# ruff: noqa: E501
"""The brain page logic and routes: one click points Pollen's conversation app at Stock or Local Mini, and nothing switches by itself."""

from __future__ import annotations

import ast
import time
from pathlib import Path

from maipai_body.bodies.reachy_mini.app_endpoint import FRONT_PORT
from maipai_body.reachy_dashboard import brain_switch

STOCK = {"label": "Stock", "description": "Pollen's hosted service.", "notice": "Audio goes to a server."}
SOURCE = Path(brain_switch.__file__).read_text()


class FakeBackend:
    """A stand-in for AppBackend that records every call and answers from fields a test sets."""

    def __init__(self, *, endpoint="hosted", connected=True, front_ok=True, model_ok=True, hosted_ok=True) -> None:
        self.endpoint_value = endpoint
        self.connected = connected
        self.front_ok_value = front_ok
        self.model_ok_value = model_ok
        self.hosted_ok_value = hosted_ok
        self.start_front_result = True
        self.calls: list[str] = []

    def endpoint(self) -> str:
        self.calls.append("endpoint")
        return self.endpoint_value

    def set_endpoint(self, endpoint: str) -> None:
        self.calls.append(f"set_endpoint:{endpoint}")
        self.endpoint_value = endpoint

    def app_connected(self) -> bool:
        self.calls.append("app_connected")
        return self.connected

    def front_ok(self) -> bool:
        self.calls.append("front_ok")
        return self.front_ok_value

    def model_ok(self) -> bool:
        self.calls.append("model_ok")
        return self.model_ok_value

    def hosted_ok(self) -> bool:
        self.calls.append("hosted_ok")
        return self.hosted_ok_value

    def start_front(self) -> bool:
        self.calls.append("start_front")
        return self.start_front_result


class FakeHandler:
    """The dashboard handler's three answers, recorded so a route test can read them back."""

    def __init__(self, extras: dict | None = None) -> None:
        self.server = type("Server", (), {"extras": extras if extras is not None else {}})()
        self.json_calls: list[tuple[int, object]] = []
        self.error_calls: list[tuple[int, str]] = []
        self.sent: list[tuple[int, bytes, str]] = []

    def _json(self, status: int, payload: object) -> None:
        self.json_calls.append((status, payload))

    def _error(self, status: int, message: str) -> None:
        self.error_calls.append((status, message))

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.sent.append((status, body, content_type))


def make(backend: FakeBackend, **kwargs) -> brain_switch.BrainSwitch:
    return brain_switch.BrainSwitch(backend, stock=kwargs.pop("stock", STOCK), wait=lambda seconds: None, clock=time.monotonic, **kwargs)


def test_stock_hidden_when_the_body_declares_no_stock_brain():
    status = make(FakeBackend(), stock=None).status()
    assert [option["id"] for option in status["options"]] == ["mini"]
    assert status["current"] == "stock"


def test_both_options_listed_with_selected_healthy_and_detail():
    backend = FakeBackend(endpoint="local", front_ok=True, model_ok=True, hosted_ok=True)
    options = make(backend).status()["options"]
    assert [option["id"] for option in options] == ["stock", "mini"]
    assert options[0]["selected"] is False and options[0]["healthy"] is True
    assert options[0]["label"] == STOCK["label"] and options[0]["notice"] == STOCK["notice"]
    assert options[0]["detail"] == "The hosted service answers."
    assert options[1]["selected"] is True and options[1]["healthy"] is True
    assert options[1]["label"] == "Local Mini"
    assert options[1]["detail"] == "The speech front and the model server are running on this computer."


def test_unhealthy_ends_get_their_plain_detail_texts():
    backend = FakeBackend(front_ok=False, model_ok=False, hosted_ok=False)
    options = make(backend).status()["options"]
    assert options[0]["healthy"] is False
    assert options[0]["detail"] == "The hosted service does not answer. Check your internet connection."
    assert options[1]["healthy"] is False
    assert options[1]["detail"] == "Local Mini is not running on this computer. Start it, then press Switch."


def test_robot_error_gives_current_none_and_the_error_text():
    class Broken(FakeBackend):
        def endpoint(self) -> str:
            self.calls.append("endpoint")
            raise brain_switch.AppEndpointError("Pollen's app did not answer.")

    status = make(Broken()).status()
    assert status["current"] is None
    assert status["error"] == "The robot did not answer. Check it is awake, then reload this page."


def test_switch_to_mini_when_healthy_sets_local_once_and_returns_ok():
    backend = FakeBackend(endpoint="hosted")
    result = make(backend).switch("mini")
    assert result["ok"] is True and result["current"] == "mini" and result["auto_switch"] == 0
    assert backend.calls.count("set_endpoint:local") == 1
    assert result["message"] == "The robot now uses Local Mini."


def test_switch_to_mini_when_unhealthy_tries_the_starter_once_then_says_so():
    backend = FakeBackend(endpoint="hosted", front_ok=False, model_ok=False)
    backend.start_front_result = False
    result = make(backend).switch("mini")
    assert result["ok"] is False and result["current"] == "stock"
    assert backend.calls.count("start_front") == 1
    assert "set_endpoint" not in "".join(backend.calls)
    assert result["message"] == "Local Mini is not running on this computer, so the robot stays on Stock. Start it, then press Switch again."


def test_starter_that_works_then_the_switch_proceeds():
    class Restarting(FakeBackend):
        """The front is down at first and comes up once the starter has run."""

        def start_front(self) -> bool:
            self.calls.append("start_front")
            self.front_ok_value = True
            self.model_ok_value = True
            return True

    backend = Restarting(endpoint="hosted", front_ok=False, model_ok=False)
    result = make(backend).switch("mini")
    assert result["ok"] is True and result["current"] == "mini"
    assert backend.calls.index("start_front") < backend.calls.index("set_endpoint:local")


def test_connect_timeout_keeps_the_one_set_call_and_never_reverts():
    backend = FakeBackend(endpoint="hosted", connected=False)
    result = make(backend, connect_timeout_s=3.0, poll_s=1.0).switch("mini")
    assert result["ok"] is False and result["auto_switch"] == 0
    assert backend.calls.count("set_endpoint:local") == 1
    assert "set_endpoint:hosted" not in backend.calls
    assert result["message"] == (
        "The app did not connect to Local Mini within 3 seconds. The robot stays on Local Mini; press Switch to Stock to go back yourself."
    )


def test_switch_to_stock_sets_hosted():
    backend = FakeBackend(endpoint="local")
    result = make(backend).switch("stock")
    assert result["ok"] is True and result["current"] == "stock"
    assert backend.calls.count("set_endpoint:hosted") == 1
    assert result["message"] == f"The robot now uses {STOCK['label']}."


def test_unknown_brain_names_what_exists_and_changes_nothing():
    backend = FakeBackend()
    result = make(backend).switch("quantum")
    assert result["ok"] is False and result["current"] == "stock"
    assert "quantum" in result["message"] and "stock" in result["message"] and "mini" in result["message"]
    assert "set_endpoint" not in "".join(backend.calls)


def test_unknown_brain_when_stock_is_hidden_names_only_mini():
    backend = FakeBackend()
    result = make(backend, stock=None).switch("nope")
    assert result["ok"] is False
    assert "mini" in result["message"] and "stock" not in result["message"]


def test_already_current_and_connected_makes_no_set_call():
    backend = FakeBackend(endpoint="local")
    result = make(backend).switch("mini")
    assert result["ok"] is True and result["seconds"] == 0.0
    assert "set_endpoint:local" not in backend.calls


def test_two_clicks_run_one_after_the_other_under_the_lock():
    backend = FakeBackend(endpoint="hosted")
    switch = make(backend)
    results = [switch.switch("mini"), switch.switch("stock")]
    assert [result["current"] for result in results] == ["mini", "stock"]
    assert backend.calls[-2:] == ["set_endpoint:hosted", "app_connected"]


def test_get_route_answers_api_brain_and_passes_other_paths_on():
    switch = make(FakeBackend())
    handler = FakeHandler({"brain_switch": switch})
    assert brain_switch.get_route(handler, "/api/brain") is True
    assert handler.json_calls[0][0] == 200
    assert handler.json_calls[0][1]["current"] == "stock"
    assert brain_switch.get_route(handler, "/elsewhere") is False


def test_post_route_switches_and_rejects_a_bad_brain_name():
    switch = make(FakeBackend())
    handler = FakeHandler({"brain_switch": switch})
    assert brain_switch.post_route(handler, "/api/brain/switch", {"brain": "mini"}) is True
    assert handler.json_calls[0][0] == 200 and handler.json_calls[0][1]["ok"] is True

    bad = FakeHandler({"brain_switch": switch})
    assert brain_switch.post_route(bad, "/api/brain/switch", {"brain": "quantum"}) is True
    assert bad.error_calls[0][0] == 400 and "quantum" in bad.error_calls[0][1]
    assert brain_switch.post_route(bad, "/api/other", {"brain": "mini"}) is False


def test_make_switch_fake_round_trip_between_hosted_and_local():
    switch = brain_switch.make_switch("192.0.2.7", fake=True, stock=STOCK)
    assert switch.status()["current"] == "stock"
    assert switch.switch("mini")["current"] == "mini"
    assert switch.switch("stock")["current"] == "stock"
    assert switch.switch("mini")["current"] == "mini"


def test_app_backend_defaults_use_the_shared_ports():
    backend = brain_switch.AppBackend("192.0.2.7")
    assert backend.front_port == FRONT_PORT
    assert backend.model_url == "http://127.0.0.1:8092/v1"


def test_module_has_no_level_time_sleep_call():
    tree = ast.parse(SOURCE)
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    names = []
    for call in calls:
        target = call.func
        names.append(".".join(part for part in (getattr(target, "value", None) and getattr(target.value, "id", None), getattr(target, "attr", None)) if part))
    assert "time.sleep" not in names


def test_brain_switch_imports_no_other_maipai_repo():
    tree = ast.parse(SOURCE)
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    roots = {module.split(".")[0] for module in modules}
    assert roots == {"__future__", "collections", "threading", "time", "urllib", "maipai_body"}, sorted(roots)

def test_the_apps_endpoint_words_map_to_the_page_words():
    """Regression (2026-12-11): the app says hosted or local; hosted must read as Stock, local as Local Mini."""
    assert make(FakeBackend(endpoint="hosted")).status()["current"] == "stock"
    assert make(FakeBackend(endpoint="local")).status()["current"] == "mini"
