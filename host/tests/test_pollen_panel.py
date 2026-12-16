"""The Pollen panel reads personalities, gestures, clips and language from the robot app (slice 5).

Every section that has a known read method is read with one JSON-RPC call.
A section whose call fails or comes back garbled reports ok=False with a plain message
that says the robot did not answer and what to do next. A section with no known read method
reports ok=False as well, so the panel never guesses a method name. The tests use a fake call.
"""

from __future__ import annotations

import pytest

from maipai_body.bodies.reachy_mini import pollen_panel


class FakeCall:
    """A fake ``call(method, params)``: canned replies per method, raises or returns junk."""

    def __init__(
        self, replies: dict[str, object] | None = None, *, fail: set[str] | None = None
    ) -> None:
        self.replies = replies or {}
        self.fail = fail or set()
        self.seen: list[tuple[str, dict]] = []

    def __call__(self, method: str, params: dict | None = None) -> object:
        self.seen.append((method, dict(params or {})))
        if method in self.fail:
            raise RuntimeError("the robot did not answer")
        return self.replies.get(method, {})


def test_snapshot_has_one_entry_per_section():
    snapshot = pollen_panel.PollenPanel(FakeCall()).snapshot()
    assert set(snapshot) == {"personalities", "gestures", "clips", "language"}


def test_personalities_section_lists_the_names_from_the_robot():
    people = [{"name": "sage"}, {"name": "marlow"}]
    call = FakeCall({"personalities.list": {"personalities": people}})
    section = pollen_panel.PollenPanel(call).snapshot()["personalities"]
    assert section["ok"] is True
    assert [p["name"] for p in section["personalities"]] == ["sage", "marlow"]
    assert ("personalities.list", {}) in call.seen


def test_gestures_section_is_unavailable_until_a_read_method_exists():
    call = FakeCall({"gestures.get": {"enabled": True, "level": "when_sure"}})
    section = pollen_panel.PollenPanel(call).snapshot()["gestures"]
    assert section["ok"] is False
    assert "gestures" in section["message"].lower()
    assert "read method" in section["message"]
    assert "conversation.md" in section["message"]


def test_clips_section_is_unavailable_until_a_read_method_exists():
    call = FakeCall({"clips.list": {"clips": {"laughing1": "a laugh"}}})
    section = pollen_panel.PollenPanel(call).snapshot()["clips"]
    assert section["ok"] is False
    assert "clips" in section["message"].lower()
    assert "read method" in section["message"]
    assert "conversation.md" in section["message"]


def test_language_section_reports_the_current_code():
    call = FakeCall({"language.get": {"language": "fr"}})
    section = pollen_panel.PollenPanel(call).snapshot()["language"]
    assert section["ok"] is True
    assert section["language"] == "fr"
    assert ("language.get", {}) in call.seen


def test_a_failing_call_marks_that_section_unavailable_with_a_plain_message():
    call = FakeCall(fail={"personalities.list"})
    section = pollen_panel.PollenPanel(call).snapshot()["personalities"]
    assert section["ok"] is False
    assert "did not answer" in section["message"]
    assert "reload" in section["message"].lower()


def test_an_exception_from_the_call_never_escapes_the_snapshot():
    class AngryCall:
        def __call__(self, method: str, params: dict | None = None) -> object:
            raise OSError("connection refused")

    snapshot = pollen_panel.PollenPanel(AngryCall()).snapshot()
    assert all(section["ok"] is False for section in snapshot.values())
    read = {key: value for key, value in snapshot.items() if key in ("personalities", "language")}
    assert all("did not answer" in section["message"] for section in read.values())


def test_a_garbled_reply_marks_the_section_unavailable():
    call = FakeCall({"personalities.list": "not-a-dict", "language.get": 42})
    snapshot = pollen_panel.PollenPanel(call).snapshot()
    assert snapshot["personalities"]["ok"] is False
    assert snapshot["language"]["ok"] is False
    # An empty dict reply is still a valid shape, so these two sections stay readable.
    assert snapshot["gestures"]["ok"] is False
    assert snapshot["clips"]["ok"] is False


def test_missing_keys_in_a_good_reply_fall_back_to_empty_values():
    call = FakeCall({"personalities.list": {}, "language.get": {}})
    snapshot = pollen_panel.PollenPanel(call).snapshot()
    assert snapshot["personalities"]["personalities"] == []
    assert snapshot["language"]["language"] is None


def test_only_read_methods_are_called_and_params_are_empty():
    call = FakeCall()
    pollen_panel.PollenPanel(call).snapshot()
    methods = [method for method, _ in call.seen]
    assert methods == ["personalities.list", "language.get"]
    assert all(params == {} for _, params in call.seen)


def test_call_is_never_invoked_with_an_unknown_method():
    """Guards against guessing: only the two documented read methods go out over the wire."""
    call = FakeCall(
        {"personalities.list": {"personalities": []}, "language.get": {"language": "en"}}
    )
    pollen_panel.PollenPanel(call).snapshot()
    called = {method for method, _ in call.seen}
    assert called == {"personalities.list", "language.get"}
    assert not any(method.startswith(("gestures.", "clips.")) for method in called)


def test_every_method_used_appears_in_app_endpoint_or_the_stock_docs():
    """Guards against guessing: each method name must be written down somewhere real."""
    from pathlib import Path

    root = Path(pollen_panel.__file__).resolve().parents[3]
    prior_art = root.parent / "docs/design/reachy-experience/prior-art/02-pollen-apps-and-wake.md"
    sources = [
        (root / "maipai_body/bodies/reachy_mini/app_endpoint.py").read_text(encoding="utf-8"),
        (root.parent / "docs/dev/stock-robot/conversation.md").read_text(encoding="utf-8"),
        (root.parent / "docs/dev/stock-robot/personality-and-tools.md").read_text(encoding="utf-8"),
        (root.parent / "docs/dev/stock-robot/movement-and-vision.md").read_text(encoding="utf-8"),
        prior_art.read_text(encoding="utf-8"),
    ]
    combined = "\n".join(sources)
    # Some namespaces appear with a wildcard (gestures.*, personalities.*), others by name.
    known = {
        "personalities.list": "personalities.*",
        "language.get": "language.get",
        "conversation.status": "conversation.status",
    }
    for method in ("personalities.list", "language.get"):
        needle = known[method]
        assert method in combined or needle in combined, f"{method} appears nowhere real"


def test_the_clips_section_stays_ready_for_when_a_read_method_lands():
    """The stock docs describe recorded moves as clips, but they name no read method yet."""
    from pathlib import Path

    root = Path(pollen_panel.__file__).resolve().parents[3]
    text = (root.parent / "docs/dev/stock-robot/movement-and-vision.md").read_text(encoding="utf-8")
    assert "Recorded moves" in text
    snapshot = pollen_panel.PollenPanel(FakeCall()).snapshot()
    assert snapshot["clips"]["ok"] is False
    assert "clips" in snapshot["clips"]["message"].lower()


@pytest.mark.parametrize("garbled", [None, [], "text", 7])
def test_any_non_dict_reply_is_unavailable(garbled):
    class JunkCall:
        def __call__(self, method: str, params: dict | None = None) -> object:
            return garbled

    snapshot = pollen_panel.PollenPanel(JunkCall()).snapshot()
    assert all(section["ok"] is False for section in snapshot.values())
