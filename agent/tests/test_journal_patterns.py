"""Journal lines the kit reacts to, checked against the app 1.3.1 fixture; and the fake daemon."""
import json
import pathlib
import urllib.request

import fake_daemon
import agent_service

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "journal-app-1.3.1.txt"


def fixture_lines():
    for raw in FIXTURE.read_text().splitlines():
        if raw and not raw.startswith("#"):
            kind, line = raw.split("\t", 1)
            yield kind, line


def test_each_fixture_line_gets_its_kind():
    seen = set()
    for kind, line in fixture_lines():
        hit = agent_service.parse_journal_line(line)
        assert (hit[0] if hit else "-") == kind, line
        seen.add(kind)
    assert seen >= {pattern_kind for _, pattern_kind in agent_service.JOURNAL_PATTERNS}


def test_dance_captures_move_and_repeat():
    assert agent_service.parse_journal_line("Tool call: dance move=jackson_square repeat=3") == ("dance", ("jackson_square", "3"))


def test_unrelated_line_is_ignored():
    assert agent_service.parse_journal_line("uvicorn.access - INFO - GET /api/state/full 200") is None


def test_fake_daemon_serves_state():
    server, base = fake_daemon.start()
    try:
        with urllib.request.urlopen(base + "/api/state/full") as r:
            assert json.loads(r.read())["head_pose"]["pitch"] > 0.3
    finally:
        server.shutdown()
