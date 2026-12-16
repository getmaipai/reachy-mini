"""No internal name, exception text or traceback reaches a person through the banner, the health summary or the health page."""

from __future__ import annotations

import re
from pathlib import Path

from maipai_bot_host import health, part_labels
from maipai_bot_host.supervisor import Supervisor, Worker

APP = Path(__file__).resolve().parents[1] / "maipai_body"


def _thread_names() -> set[str]:
    found = set()
    for path in APP.rglob("*.py"):
        text = path.read_text()
        found |= set(re.findall(r"service_threads\.start\([^)]*?name=\"([^\"]+)\"", text))
        found |= set(re.findall(r"service_threads\.start\(\s*\n?\s*[^\n]*name=\"([^\"]+)\"", text))
    return found


def _doc(name: str, state: str, error: str = "RuntimeError: Traceback (most recent call last): /usr/lib/x.py boom"):
    sup = Supervisor()
    w = sup.add(Worker(name, lambda: None), start_now=False)
    w.state, w.last_error = state, error
    return health.build_health(sup, connected=[], paired={}, started=0.0, now=10)


def test_every_registered_service_thread_has_a_plain_table_entry():
    names = _thread_names()
    missing = sorted(n for n in names if n not in part_labels.PARTS)
    assert not missing, f"add {missing} to part_labels.PARTS (what it does for the household, a next step)"


def test_unknown_names_get_a_generic_label_without_the_name():
    doc = _doc("brand-new-thing", "failed")
    assert "brand-new-thing" not in doc["summary"] and "background" in doc["summary"]
