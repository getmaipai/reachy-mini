"""The interim front starts with telemetry off, so nothing it loads phones home from the nearby computer."""
import pathlib
import re

ROUTE_A = pathlib.Path(__file__).resolve().parents[1] / "route-a"
SERVE = ROUTE_A / "serve.sh"


def front_launch():
    """The command line that starts speech-to-speech, as one string."""
    text = SERVE.read_text()
    match = re.search(r"^(\s*)(\S.*?)nohup \"\$VENV/bin/speech-to-speech\".*$", text, re.M)
    assert match, "serve.sh does not start speech-to-speech"
    return " ".join(match.group(0).split())


def test_plan_jw8_serve_sets_telemetry_off():
    launch = front_launch()
    for name in ("HF_HUB_DISABLE_TELEMETRY", "DO_NOT_TRACK"):
        assert re.search(rf"(^| ){name}=1 ", launch), f"the front launch does not set {name}=1: {launch}"
    assert re.search(r"(^| )HF_HUB_OFFLINE=", launch), f"the front launch lost HF_HUB_OFFLINE: {launch}"


# The plan row names this test without the prefix; same check.
test_serve_sets_telemetry_off = test_plan_jw8_serve_sets_telemetry_off