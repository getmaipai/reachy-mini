"""Where Pollen's daemon answers and where its Pythons live is said once, in daemon_link.py."""
import os
import pathlib
import subprocess
import sys

import fake_daemon

AGENT = pathlib.Path(__file__).resolve().parents[1]


def test_plan_c1_the_look_around_follows_agent_api():
    server, url = fake_daemon.start({"/api/state/full": {"from": "the stand-in"}})
    try:
        env = dict(os.environ, AGENT_API=url + "/", PYTHONPATH=os.pathsep.join([str(AGENT), *sys.path]))
        result = subprocess.run([sys.executable, "-c", "import home_survey; print(home_survey.daemon_get('/api/state/full')['from'])"],
                                env=env, cwd=AGENT, capture_output=True, text=True, timeout=30)
    finally:
        server.shutdown()
    assert result.stdout.strip() == "the stand-in", result.stderr


def test_plan_c1_the_address_and_venvs_are_written_in_one_python_file():
    said = {p.name for p in AGENT.glob("*.py")
            if any(text in line.split("#")[0] for line in p.read_text().splitlines() if not line.startswith("Run with ")
                   for text in ("127.0.0.1:8000", "/venvs/"))}
    assert said == {"daemon_link.py"}


def test_plan_c1_the_apps_python_override_reaches_every_caller():
    env = dict(os.environ, AGENT_REACHY_PYTHON="/opt/test/python", PYTHONPATH=os.pathsep.join([str(AGENT), *sys.path]))
    result = subprocess.run([sys.executable, "-c", "import daemon_link; print(daemon_link.apps_python())"],
                            env=env, capture_output=True, text=True, timeout=30)
    assert result.stdout.strip() == "/opt/test/python", result.stderr


def test_plan_c1_the_governor_script_takes_agent_api_too():
    assert "${AGENT_API:-http://127.0.0.1:8000}" in (AGENT / "governor.sh").read_text()
