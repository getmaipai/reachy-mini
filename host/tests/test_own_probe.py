"""Own mode tells the owner plainly what their stack lacks."""

from __future__ import annotations

import pytest
from maipai_body.own_probe import probe
from own_stack_fake import OwnStack


def run(stack, **kw):
    return probe(stack.url, "test", stack.url, stack.url, **kw)


def test_full_stack_lacks_nothing():
    with OwnStack() as s:
        r = run(s)
    assert r.reachable and r.lacks == ()
    assert "works for talking, hearing" in r.say()


@pytest.mark.parametrize(
    ("switch", "word"),
    [("stt", "speech to text"), ("tts", "text to speech"), ("tools", "tool calls"), ("vision", "picture input")],
)
def test_each_missing_part_is_named_alone(switch, word):
    with OwnStack(**{switch: False}) as s:
        r = run(s)
    assert r.reachable and r.lacks == (word,)
    assert word in r.say()


def test_no_speech_urls_means_both_speech_parts_lack():
    with OwnStack() as s:
        r = probe(s.url, "test", "", "")
    assert r.lacks == ("speech to text", "text to speech")


def test_unreachable_model_says_what_to_do():
    r = probe("http://127.0.0.1:9", "test", "http://127.0.0.1:9", "http://127.0.0.1:9", timeout=1.0)
    assert not r.reachable and r.lacks == ()
    assert "Check the address" in r.say() and "http://127.0.0.1:9" in r.say()
