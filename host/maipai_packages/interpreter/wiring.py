"""How the host builds the one interpreter from robot.toml: the owner's model, the route, the start language. One object per process,
shared by the brain's handler and the dashboard, so the switch the person presses is the switch the turn reads."""

from __future__ import annotations

from maipai_packages.interpreter.core import Interpreter

_SHARED: Interpreter | None = None


def shared() -> Interpreter | None:
    return _SHARED


def reset() -> None:
    global _SHARED
    _SHARED = None


def _route_from(config):
    def route() -> str:
        if getattr(config, "brain", "llm") == "home":
            return "home"
        return "own"

    return route


def configure(config) -> Interpreter:
    """The interpreter for this host: made once, reused by every later call."""
    global _SHARED
    if _SHARED is not None:
        return _SHARED
    from maipai_packages import chat_model

    try:
        ask = chat_model.chat_function(config.llm.url, getattr(config.llm, "model", "") or "", getattr(config.llm, "api_key_env", "") or "", temperature=0, timeout=20.0)
    except ValueError:
        ask = None  # no model yet: the page says to choose a brain
    _SHARED = Interpreter(ask, route=_route_from(config), target=config.packages.interpreter.target_language)
    return _SHARED
