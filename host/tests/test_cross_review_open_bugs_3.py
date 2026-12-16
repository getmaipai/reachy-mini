# ruff: noqa: E501
"""Open bugs found by the red team of the fixed code (playground report 17, 2026-11-18). Same rules as test_cross_review_open_bugs_2.py: each test states the behavior the code should have and
fails today (strict xfail); the first docstring line names the owner; delete the marker when it is fixed."""

from __future__ import annotations

import pytest

from maipai_packages.memory_notes.admission import AdmissionError, check_note

bug = pytest.mark.xfail(strict=True)


@pytest.mark.parametrize("text", ["the pass word is plum", "p a s s w o r d is plum", "my secret word is plum", "the wi-fi key is abcd1234efgh"])
def test_a_note_that_spells_a_credential_word_apart_or_with_another_everyday_word_is_refused(text):
    """owner: app (memory_notes/admission.py; red team of the fixed credential words). The refused words match whole words: "pass word", spaced letters, "secret word" and "wi-fi key" slip through. A word list can never be complete; the lasting fix is to refuse a note that holds a short secret-looking value after any of these everyday cue words, or to keep notes to a small set of kinds."""
    with pytest.raises(AdmissionError):
        check_note(text)


@pytest.mark.parametrize("text", ["passw0rd is plum", "pa55word is plum"])
def test_a_note_with_a_digit_for_a_letter_in_the_word_password_is_refused(text):
    """owner: app (memory_notes/admission.py; red team). The fold handles accents and look-alike letters but not digits used as letters (0 for o, 5 for s, 3 for e, 1 for l)."""
    with pytest.raises(AdmissionError):
        check_note(text)


def test_a_note_with_a_driver_license_or_vault_code_number_is_refused():
    """owner: app (memory_notes/admission.py; red team). Government ids are caught as social security and passport numbers; a driver license number and a vault or safe code are not."""
    for text in ("my driver license number is D1234567", "the vault code is 482913"):
        with pytest.raises(AdmissionError):
            check_note(text)
