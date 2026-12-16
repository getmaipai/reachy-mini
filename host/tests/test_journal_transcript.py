"""Parsing the daemon journal transcript lines: parse_line and TailParser."""

from __future__ import annotations

from maipai_body.bodies.reachy_mini.journal_transcript import (
    TailParser,
    TranscriptEvent,
    parse_line,
)


def test_a_plain_user_line_parses():
    event = parse_line("role=user content=hello there")
    assert event == TranscriptEvent(role="user", text="hello there", timestamp=None)


def test_an_assistant_line_with_punctuation_parses():
    event = parse_line("role=assistant content=Hi!")
    assert event is not None
    assert event.role == "assistant"
    assert event.text == "Hi!"
    assert event.timestamp is None


def test_iso_timestamp_at_the_start_is_captured():
    event = parse_line("2026-12-10T20:55:11.122Z role=user content=what time is it")
    assert event is not None
    assert event.role == "user"
    assert event.text == "what time is it"
    assert event.timestamp == "2026-12-10T20:55:11.122Z"


def test_syslog_timestamp_at_the_start_is_captured():
    event = parse_line(
        "Dec 10 20:55:11 host.example.com reachy-mini-daemon[4321]:"
        " role=assistant content=all good"
    )
    assert event is not None
    assert event.role == "assistant"
    assert event.text == "all good"
    assert event.timestamp == "Dec 10 20:55:11"


def test_prefix_noise_between_timestamp_and_fragment_is_skipped():
    line = (
        "Dec 10 20:55:11 host.example.com reachy-mini-daemon[4321]:"
        " reachy_mini.apps.manager.runner - INFO -"
        " role=user content=turn on the light"
    )
    event = parse_line(line)
    assert event is not None
    assert event.role == "user"
    assert event.text == "turn on the light"
    assert event.timestamp == "Dec 10 20:55:11"


def test_content_may_hold_equals_signs_and_quotes():
    event = parse_line('role=user content=say a=b and he said "hi" ok')
    assert event is not None
    assert event.text == 'say a=b and he said "hi" ok'


def test_trailing_whitespace_is_stripped():
    event = parse_line("role=user content=hello there   \t ")
    assert event is not None
    assert event.text == "hello there"


def test_empty_content_returns_none():
    assert parse_line("role=user content=") is None
    assert parse_line("role=user content=   ") is None


def test_non_transcript_lines_return_none():
    assert parse_line("Tool call: play_emotion emotion=happy1") is None
    assert parse_line("Stopping app reachy_mini_conversation_app") is None
    assert parse_line("") is None
    assert parse_line("   ") is None


def test_very_long_text_is_truncated_to_2000_chars():
    long_text = "x" * 5000
    event = parse_line(f"role=assistant content={long_text}")
    assert event is not None
    assert len(event.text) == 2000
    assert event.text == "x" * 2000


def test_non_ascii_text_survives():
    event = parse_line("role=user content=qu\u00e9 hora es \u2014 merci beaucoup")
    assert event is not None
    assert event.text == "qu\u00e9 hora es \u2014 merci beaucoup"


def test_tail_parser_buffers_partial_lines_across_chunks():
    parser = TailParser()
    first = parser.feed("role=user content=hello th")
    assert first == []
    events = parser.feed("ere\nrole=assistant content=Hi!\n")
    assert events == [
        TranscriptEvent(role="user", text="hello there", timestamp=None),
        TranscriptEvent(role="assistant", text="Hi!", timestamp=None),
    ]


def test_tail_parser_flush_returns_the_last_partial_line():
    parser = TailParser()
    assert parser.feed("role=user content=one") == []
    assert parser.flush() == [TranscriptEvent(role="user", text="one", timestamp=None)]
    assert parser.flush() == []


def test_tail_parser_drops_blank_and_non_transcript_buffered_lines():
    parser = TailParser()
    events = parser.feed("noise line\n\nrole=user content=two\n")
    assert events == [TranscriptEvent(role="user", text="two", timestamp=None)]
