from __future__ import annotations

import ast
from pathlib import Path

import pytest
from maipai_bot_host.brain.own_llm import NOT_INSTALLED

from maipai_body.robot_config import RobotConfig, build_brain, load_config


def test_alias_and_defaults() -> None:
    config = RobotConfig.model_validate({"brain": "standalone"})
    assert config.brain == "llm"
    assert config.remote.enabled is None  # unset: the settings page decides
    assert build_brain(config).stream_turn(None).__next__().reply_text == NOT_INSTALLED


def test_home_selection() -> None:
    assert build_brain(RobotConfig(brain="home")).__class__.__name__ == "HomeBrain"


def test_unknown_key_names_key_and_action(tmp_path: Path) -> None:
    path = tmp_path / "robot.toml"
    path.write_text("[llm]\nmodel = 'm'\nsecret = 'x'\n", encoding="utf-8")
    with pytest.raises(ValueError, match="llm.secret.*Correct or remove"):
        load_config(path)


def test_first_run_copies_example(tmp_path: Path, capsys) -> None:
    path = tmp_path / "robot.toml"
    assert load_config(path).brain == "llm"
    assert path.exists()
    assert str(path) in capsys.readouterr().out


def test_own_brain_has_no_home_imports() -> None:
    from maipai_bot_host.brain import own_llm

    root = Path(own_llm.__file__).parent
    for file in root.glob("own_llm*.py"):
        tree = ast.parse(file.read_text(encoding="utf-8"))
        imported = [
            node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
        ]
        imported += [
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        ]
        assert not any("home" in name.lower() or "hub" in name.lower() for name in imported)


def test_shared_route_settings_round_trip_with_reachy_keys(tmp_path):
    from maipai_bot_host import brain_route
    from maipai_bot_host.brain.local_tools import built_in_model_active
    from maipai_bot_host.brain_setup import modes

    path = tmp_path / "robot.toml"
    path.write_text(
        'brain = "llm"\n[voice]\nspeculative_reply = true\n'
        '[llm]\nurl = "http://127.0.0.1:8081"\nmodel = "qwen2.5-1.5b-instruct"\n'
        '[local_stack]\nenabled = true\n'
    )
    assert built_in_model_active(load_config(path))
    modes.set_values(path, "", {"brain_route": "stock"})
    config = load_config(path)
    assert brain_route.read(path) == config.brain_route == "stock"
    assert config.voice.speculative_reply
    assert not built_in_model_active(config)


def test_body_registration_keeps_optional_adapters_lazy(tmp_path):
    import os
    import subprocess
    import sys

    env = {**os.environ, "MAIPAI_BOT_DATA_DIR": str(tmp_path)}
    subprocess.run(
        [sys.executable, "-c", """
import sys
import maipai_body
from maipai_bot_host.identity import current
from maipai_bot_host.services import get
assert current().product_name == "Reachy"
assert get("pairing_path")().parent.name
assert not any(name.startswith("maipai_packages") for name in sys.modules)
# The five seams live in the light maipai_bot_host.seams registry (0.9.1), so the speech engines are not loaded early.
assert "maipai_bot_host.speech.kws" not in sys.modules
# numpy loads with the HAL seam, which the shared expression and dashboard hooks (bot-host 0.24.0) import when this package registers them.
assert "requests" not in sys.modules
from maipai_bot_host.brain.events import TurnEvent
from maipai_bot_host.speech.turn_client import TurnEvent as TransportEvent
# The shared turn client re-exports the one TurnEvent (0.9.1).
assert TransportEvent is TurnEvent
"""],
        env=env,
        check=True,
    )
