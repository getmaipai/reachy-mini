"""What the kit knows about Pollen's software lives in one data file, checked when the service starts."""
import json
import pathlib

import pytest

import agent_service

DATA = pathlib.Path(__file__).resolve().parents[1] / "data" / "pollen.json"


def test_plan_c2_version_lengths_and_patterns_come_from_the_data_file():
    data = json.loads(DATA.read_text())
    assert agent_service.SUPPORTED_APP == data["app_version"]
    assert agent_service.EMO_DUR == data["emotion_seconds"] and agent_service.DANCE_DUR == data["dance_seconds"]
    assert [[rx.pattern, kind] for rx, kind in agent_service.JOURNAL_PATTERNS] == data["journal_patterns"]


@pytest.mark.parametrize("seen", ["9.9.9", None])
def test_plan_c2_a_wrong_installed_version_logs_a_clear_error(monkeypatch, seen):
    lines = []
    monkeypatch.setattr(agent_service, "log", lines.append)
    monkeypatch.setattr(agent_service, "app_version", lambda: seen)
    agent_service.check_app_version()
    assert len(lines) == 1 and lines[0].startswith("ERROR: ")
    assert (seen or "not installed") in lines[0] and agent_service.SUPPORTED_APP in lines[0] and "data/pollen.json" in lines[0]


def test_plan_c2_the_proved_version_logs_nothing(monkeypatch):
    lines = []
    monkeypatch.setattr(agent_service, "log", lines.append)
    monkeypatch.setattr(agent_service, "app_version", lambda: agent_service.SUPPORTED_APP)
    agent_service.check_app_version()
    assert lines == []


@pytest.mark.parametrize("text", [None, "{", '{"app_version": "1"}',
                                  '{"app_version": "1", "emotion_seconds": {}, "dance_seconds": {}, "journal_patterns": [["(", "x"]]}'])
def test_plan_c2_a_missing_or_broken_data_file_says_what_to_do(tmp_path, text):
    path = tmp_path / "pollen.json"
    if text is not None:
        path.write_text(text)
    with pytest.raises(RuntimeError, match="Deploy the kit again"):
        agent_service.load_pollen(str(path))
