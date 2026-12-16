from __future__ import annotations

import sys

from maipai_bot_host.speech.kws import STOP_WORD_PHRASES, StopWordsDetector, render_stop_keywords


class FakeEngine:
    def __init__(self, tags=()):
        self.tags = list(tags)
        self.begins = 0

    def begin(self):
        self.begins += 1

    def accept(self, _block):
        return self.tags.pop(0) if self.tags else None

    def finish(self):
        return None


def test_stop_words_detector_matches_only_the_closed_phrase_list():
    detector = StopWordsDetector(FakeEngine(["@not_stop", "@stop_it", "@stop"]))
    assert detector.accept(None) is None
    assert detector.accept(None) == "stop it"
    assert detector.accept(None) == "stop"  # also accepts “stop” inside “stop by the shop”


def test_stop_keyword_file_is_rendered_from_the_single_phrase_list(tmp_path, monkeypatch):
    class FakeSentencePiece:
        def __init__(self, model_file):
            assert model_file == str(tmp_path / "bpe.model")

        def encode(self, phrase, out_type):
            assert out_type is str
            return [phrase]

    fake_module = type("SP", (), {"SentencePieceProcessor": FakeSentencePiece})
    monkeypatch.setitem(sys.modules, "sentencepiece", fake_module)
    output = render_stop_keywords(tmp_path / "bpe.model")
    assert [line.split(" @", 1)[1] for line in output.splitlines()] == [
        phrase.replace(" ", "_") for phrase in STOP_WORD_PHRASES
    ]
    assert "stop" in STOP_WORD_PHRASES
