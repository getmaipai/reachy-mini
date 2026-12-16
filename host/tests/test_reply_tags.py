"""Mood tags are removed from spoken replies and become expression cues."""

from maipai_bot_host import reply_tags
from maipai_bot_host.speech.reply_stream import ReplyTagger, TagStripper


def _run(chunks, **kwargs):
    tagger = ReplyTagger(**kwargs)
    items = []
    for chunk in chunks:
        items.extend(tagger.feed(chunk))
    items.extend(tagger.flush())
    return items


def test_mood_names_are_listed_and_prompt_tags_are_added_once():
    assert "happy" in reply_tags.MOODS and "sad" in reply_tags.MOODS
    assert set(reply_tags.MOOD_CUE) == set(reply_tags.MOODS)
    prompt = reply_tags.persona_with_tags("You are kind.")
    assert all(f"[{mood}]" in prompt for mood in reply_tags.MOODS)
    assert reply_tags.persona_with_tags(prompt) == prompt


def test_mood_tags_split_across_chunks_are_removed_from_speech():
    items = _run(["[hap", "py] Sure, ", "I can do that."])
    assert [item.text for item in items if item.text] == ["Sure, I can do that."]
    assert [(cue.kind, cue.name) for item in items for cue in item.cues] == [("mood", "happy")]


def test_disabled_moods_remove_tags_without_emitting_cues():
    items = _run(["[happy] Hi there."], moods=False)
    assert [item.text for item in items if item.text] == ["Hi there."]
    assert not any(item.cues for item in items)


def test_plain_stripper_removes_bracketed_tags():
    assert TagStripper().feed("Hi [x] there.") == "Hi  there."


