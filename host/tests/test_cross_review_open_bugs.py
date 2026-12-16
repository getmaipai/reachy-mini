# ruff: noqa: E501
"""Open bugs found by reading shared host packages as a tester (review report 4, 2026-11-18).

Each test states the behavior the code should have. The app track's bugs are fixed and their tests are now plain regression tests;
the firmware track's lock bug is still marked strict xfail so the suite stays green;
`pytest --runxfail tests/test_cross_review_open_bugs.py` shows every one failing. When an owner fixes a bug, the test turns into
an unexpected pass and fails the run: delete its marker (the test then stays as the regression test). Nothing here fixes code."""

from __future__ import annotations

import pytest

from maipai_packages.home_assistant import HomeAssistant
from maipai_packages.memory_notes.admission import AdmissionError, check_note
from maipai_packages.memory_notes.store import NotesStore

bug = pytest.mark.xfail(strict=True)


# ---- memory_notes (app track) -------------------------------------------------------------------------------

def test_forget_matches_whole_words_not_pieces_of_words(tmp_path):
    """Owner: app track. `forget cat` also removes a note about a "location" because "cat" sits inside it (substring match): silent data loss."""
    store = NotesStore(tmp_path)
    store.add("sam", "the cat is called Mo")
    store.add("sam", "the dentist is at the new location on Main Street")
    assert store.forget("sam", "cat") == 1
    assert [row[2] for row in store.read("sam")] == ["the dentist is at the new location on Main Street"]


@pytest.mark.parametrize("text", ["the wifi passwords are on the fridge", "my api keys are in the shed", "the tokens are in the drawer"])
def test_plural_credential_words_are_refused_like_the_singular(text):
    """Owner: app track. The refusal pattern ends in \\b after "password", so "passwords", "api keys" and "tokens" are stored."""
    with pytest.raises(AdmissionError):
        check_note(text)


def test_fullwidth_letters_cannot_hide_a_credential_word():
    """Owner: app track. The coding companion folds fullwidth forms before its checks (clean.py); the notes check does not."""
    with pytest.raises(AdmissionError):
        check_note("my ｐａｓｓｗｏｒｄ is hunter2")


# ---- home_assistant (app track) -----------------------------------------------------------------------------

class _Resp:
    status_code = 200

    def __init__(self, content=b""):
        self.content = content

    def raise_for_status(self):
        return None


class _Session:
    def __init__(self):
        self.gets = []

    def get(self, url, **kw):
        self.gets.append(url)
        return _Resp(b"\xff\xd8\xff" + b"x" * 64)

    def post(self, url, **kw):  # a conversation answer
        r = _Resp()
        r.json = lambda: {"response": {"speech": {"plain": {"speech": "ok"}}}}
        return r


def test_a_camera_name_inside_another_word_does_not_send_a_picture_to_the_model(monkeypatch):
    """Owner: app track. Camera "door" matches "indoor" and "show" is a trigger word, so a question about the indoor temperature
    takes a camera snapshot and sends it to the configured model. Names must match as whole words."""
    monkeypatch.setenv("MAIPAI_HA_TOKEN", "test-token-value")
    session, asked = _Session(), []
    ha = HomeAssistant(
        "http://192.0.2.20:8123", cameras={"door": "camera.door"}, session=session, allow_plain_http=True,
        allow_unidentified=True, ask_model=lambda q, jpeg: asked.append(q) or "a hallway",
    )
    ha.handle("Home Assistant, show me the indoor temperature")
    assert not session.gets and not asked


