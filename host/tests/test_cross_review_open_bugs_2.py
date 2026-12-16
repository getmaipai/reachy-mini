# ruff: noqa: E501
"""Open bugs found by cross-review round 2 (playground report 15, 2026-11-18): a tester's read of the SF19 to SF31 patches, the host key exchange and update header, the
packages (memory notes, Home Assistant, coding companion), the web flasher and the release script, plus what the hostile peer run showed.

Each test states the behavior the code should have and fails today; it is marked strict xfail so the suite stays green. `pytest --runxfail tests/test_cross_review_open_bugs_2.py`
shows every one failing. The first line of each docstring names the owner. When an owner fixes a bug the test turns into an unexpected pass and fails the run: delete its
marker and the test stays as the regression test. Nothing here fixes code."""

from __future__ import annotations

from pathlib import Path

import pytest

from maipai_packages.coding_companion.clean import clean_project, clean_text
from maipai_packages.home_assistant import HomeAssistant
from maipai_packages.memory_notes.admission import AdmissionError, check_note

bug = pytest.mark.xfail(strict=True)


# ---- packages (owner: app) ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["my pw is hunter2", "the wifi passwd is blue42"])
def test_a_note_with_a_short_word_for_password_is_refused(text):
    """owner: app (memory_notes/admission.py). The refused words list password, passcode, pin and token but not the everyday short forms pw and passwd."""
    with pytest.raises(AdmissionError):
        check_note(text)


@pytest.mark.parametrize("text", ["my social security number is 123 45 6789", "ssn 123456789", "my passport number is X12345678"])
def test_a_note_with_a_government_id_that_is_not_written_with_dashes_is_refused(text):
    """owner: app (memory_notes/admission.py). Only the dashed nine digit form is caught; spaces, no separators and a passport number are stored."""
    with pytest.raises(AdmissionError):
        check_note(text)


@pytest.mark.parametrize("text", ["key is AKIAFAKETESTKEY12345", "bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.abcdefghijk"])
def test_a_note_with_a_cloud_key_id_or_a_signed_token_is_refused(text):
    """owner: app (memory_notes/admission.py). Only sk-, ghp-, tskey- and xox prefixes are recognized; an AWS access key id and a JWT are stored and later read into the model's prompt."""
    with pytest.raises(AdmissionError):
        check_note(text)


def test_a_spoken_this_is_adult_does_not_open_that_adults_notes_to_a_voice_nobody_recognized():
    """owner: app, needs a decision from Jesse (memory_notes/store.py Notes.handle). "this is Sam" from an unidentified speaker holds Sam's notes open for 30 minutes, so a child can say it and then ask what the robot remembers; the notes' own record says a child never has notes and nobody else's notes are read."""
    from maipai_packages.memory_notes.store import Notes, NotesStore

    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        notes = Notes(NotesStore(Path(folder)), ["sam", "robin"], default_person="robin")
        notes.store.add("sam", "the surprise party is on Friday")
        notes.handle("this is sam")   # said by a voice the robot cannot tell from anyone
        reply = notes.handle("what do you remember") or ""
        assert "surprise" not in reply


def test_the_home_assistant_trigger_must_be_a_whole_word():
    """owner: app (home_assistant/client.py). handle() tests `startswith(trigger)`, so "home assistants are great" is taken as a request ("s are great") and posted to Home Assistant."""
    posted = []

    class Session:
        def post(self, url, **kw):
            posted.append(url)
            raise AssertionError("a sentence that merely starts with the trigger letters must not be sent")

    ha = HomeAssistant("http://127.0.0.1:8123", session=Session())
    assert ha.handle("home assistants are great", speaker="sam") is None


def test_a_camera_picture_is_read_with_a_size_cap_not_whole_into_memory(monkeypatch):
    """owner: app (home_assistant/client.py). snapshot() calls get() without stream=True and reads `.content` before it compares with the 3 MB limit, so a camera (or anything answering at that address) that sends gigabytes is read in full first."""
    monkeypatch.setenv("MAIPAI_HA_TOKEN", "test-token")
    seen = {}

    class Resp:
        status_code = 200

        def raise_for_status(self):
            pass

        @property
        def content(self):
            seen["read_whole_body"] = True
            return b"\xff\xd8" + b"x" * 10

        def iter_content(self, n):
            yield b"\xff\xd8" + b"x" * 10

    class Session:
        def get(self, url, **kw):
            seen["stream"] = kw.get("stream")
            return Resp()

    ha = HomeAssistant("http://127.0.0.1:8123", cameras={"door": "camera.door"}, session=Session())
    ha.snapshot("camera.door")
    assert seen.get("stream") is True and not seen.get("read_whole_body")


def test_a_project_name_that_is_a_relative_path_is_not_shown():
    """owner: app (coding_companion/clean.py). The path check needs a letter or digit before the first slash segment and a non-dot before it, so "../../etc" passes as a project name."""
    assert clean_project("../../etc") == ""


def test_a_short_cloud_key_id_in_the_request_text_is_not_shown():
    """owner: app (coding_companion/clean.py). The long-token rule starts at 32 characters; an AWS access key id has 20 and is shown on the robot's screen."""
    assert clean_text("rotate AKIAFAKETESTKEY12345 now") is None


def test_the_coding_companion_endpoint_drops_a_client_that_sends_nothing():
    """owner: app (coding_companion/server.py). _Handler has no socket timeout, so a local client that opens a connection and sends half a request holds a thread for good (and `rfile.read(length)` waits for a body that never comes)."""
    from maipai_packages.coding_companion.server import _Handler

    assert _Handler.timeout is not None


