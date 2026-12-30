"""Tests named for the promises RM-01 makes about the Reachy Mini profile."""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

from maipai_body.bodies.reachy_mini.profile import (
    REACHY_MINI_PROFILE,
    profile_for_eyes,
)

BODY_ROOT = Path(__file__).parent.parent / "maipai_body"
PROFILE_PATH = BODY_ROOT / "bodies" / "reachy_mini" / "profile.py"
SPEC_DIR = Path(__file__).parents[1] / "spec-vendor" / "spec"
SPEC_FIXTURES = SPEC_DIR / "fixtures" / "records"


def _declared_limit_literals() -> set[str]:
    """Every min/max numeric literal profile.py passes to an AxisLimit(...) call."""
    tree = ast.parse(PROFILE_PATH.read_text())
    literals: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "AxisLimit":
            for kw in node.keywords:
                if kw.arg in ("min", "max") and isinstance(kw.value, ast.Constant):
                    literals.add(repr(float(kw.value.value)))
    return literals


def test_profile_is_the_sole_source_of_limits():
    """A numeric limit the profile declares appears nowhere else in the package."""
    literals = _declared_limit_literals()
    assert literals, "expected profile.py to declare at least one AxisLimit"
    offending: list[str] = []
    for path in BODY_ROOT.rglob("*.py"):
        if "reachy_mini" not in path.parts:
            continue
        if path == PROFILE_PATH:
            continue
        text = path.read_text()
        for literal in literals:
            pattern = re.compile(rf"(?<![\d.]){re.escape(literal)}(?![\d.])")
            if pattern.search(text):
                offending.append(f"{path}: {literal}")
    assert not offending, f"a profile limit leaked outside profile.py: {offending}"


def test_host_antenna_rates_do_not_exceed_agent_limit():
    from maipai_body.expression.motion_worker import _RATE_LIMITS

    assert _RATE_LIMITS["antenna_left"] <= 60.0 * 3.141592653589793 / 180.0
    assert _RATE_LIMITS["antenna_right"] <= 60.0 * 3.141592653589793 / 180.0


def test_plan_TD3_host_limits_within_agent_range():
    """Host rate and acceleration limits do not exceed the agent's joint limits."""
    import math
    from maipai_body.expression.motion_worker import _RATE_LIMITS, _ACCEL_LIMITS

    # Agent antenna: speed=60 deg/s, accel=240 deg/s^2
    agent_antenna_speed_rad = math.radians(60.0)
    agent_antenna_accel_rad = math.radians(240.0)

    # Host antenna rates must be <= agent antenna speed
    assert _RATE_LIMITS["antenna_left"] <= agent_antenna_speed_rad
    assert _RATE_LIMITS["antenna_right"] <= agent_antenna_speed_rad

    # Host antenna accelerations must be <= agent antenna acceleration
    assert _ACCEL_LIMITS["antenna_left"] <= agent_antenna_accel_rad
    assert _ACCEL_LIMITS["antenna_right"] <= agent_antenna_accel_rad

    # Agent HEAD/BODY: speed=120 deg/s, accel=700 deg/s^2
    agent_head_speed_rad = math.radians(120.0)
    agent_head_accel_rad = math.radians(700.0)

    # Host head rates must be <= agent HEAD speed
    assert _RATE_LIMITS["head_pitch"] <= agent_head_speed_rad
    assert _RATE_LIMITS["head_yaw"] <= agent_head_speed_rad
    assert _RATE_LIMITS["head_roll"] <= agent_head_speed_rad

    # Host head accelerations must be <= agent HEAD acceleration
    assert _ACCEL_LIMITS["head_pitch"] <= agent_head_accel_rad
    assert _ACCEL_LIMITS["head_yaw"] <= agent_head_accel_rad
    assert _ACCEL_LIMITS["head_roll"] <= agent_head_accel_rad

    # Host body_yaw rate must be <= agent BODY speed
    assert _RATE_LIMITS["body_yaw"] <= agent_head_speed_rad
    assert _ACCEL_LIMITS["body_yaw"] <= agent_head_accel_rad


def test_capabilities_match_the_vocabulary_ids():
    """The profile declares only ids in the pinned shared vocabulary."""
    from maipai_body.host_seams import SPEC_VERSION

    assert SPEC_DIR.is_dir(), f"vendored spec for {SPEC_VERSION} is missing"
    capabilities = json.loads((SPEC_DIR / "vocab" / "capabilities.json").read_text())[
        "capabilities"
    ]
    assert set(REACHY_MINI_PROFILE.capabilities) <= set(capabilities)


def test_tooling_and_runtime_share_one_commons_spec_pin():
    """Every source-path consumer reads the package's single version pin."""
    from maipai_body.host_seams import SPEC_CHECKOUT, SPEC_VERSION

    assert SPEC_CHECKOUT == f"commons-tags/spec-spec-{SPEC_VERSION}/spec"
    import maipai_bot_host

    shared = Path(maipai_bot_host.__file__).parent
    consumers = (shared / "robot" / "api.py", shared / "link" / "assets.py")
    for consumer in consumers:
        assert "spec_root" in consumer.read_text()
    stamp = (Path(__file__).parents[1] / "spec-vendor" / "STAMP.md").read_text()
    assert SPEC_VERSION in stamp



def _device_model():
    model_path = SPEC_DIR / "gen" / "py" / "device_schema.py"
    module_spec = importlib.util.spec_from_file_location("spec_device_schema", model_path)
    assert module_spec is not None and module_spec.loader is not None
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_spec.name] = module
    module_spec.loader.exec_module(module)
    return module.Device


def _fixture(name: str) -> dict:
    from maipai_body.host_seams import SPEC_VERSION

    assert SPEC_DIR.is_dir(), f"vendored spec for {SPEC_VERSION} is missing"
    return json.loads((SPEC_FIXTURES / name).read_text())


def test_reachy_profiles_match_the_pinned_spec_fixtures():
    """The base and Eyes-fitted profiles match their shared Device fixtures."""
    base = _fixture("device.robot-reachy-mini.example.json")
    with_eyes = _fixture("device.robot-reachy-mini-eyes.example.json")
    device_model = _device_model()

    assert set(REACHY_MINI_PROFILE.capabilities) == set(base["capabilities"])
    eyes = profile_for_eyes(SimpleNamespace(spec=lambda: SimpleNamespace(connected=True)))
    assert set(eyes.capabilities) == set(with_eyes["capabilities"])
    assert "eyes" not in base["capabilities"]
    assert "eyes" in with_eyes["capabilities"]
    device_model.model_validate(base)
    device_model.model_validate(with_eyes)


def test_maipai_build_spec_fixture_validates_with_pinned_device_model():
    """The other body fixture shipped with BODY-VOCAB-01 remains valid."""
    device_model = _device_model()
    fixture = _fixture("device.robot-maipai-build.example.json")
    vocab = json.loads((SPEC_DIR / "vocab" / "capabilities.json").read_text())["capabilities"]
    assert set(fixture["capabilities"]) <= set(vocab)
    device_model.model_validate(fixture)


def test_physical_cuts_are_empty_for_this_body():
    """This body has no hardware mute switch or camera shutter (design record section 8)."""
    assert REACHY_MINI_PROFILE.physical_cuts == []


def test_speech_placement_is_pod_tier_for_v0_1():
    """The v0.1 baseline speech placement (design record decision 4)."""
    assert REACHY_MINI_PROFILE.speech_placement == "pod"
