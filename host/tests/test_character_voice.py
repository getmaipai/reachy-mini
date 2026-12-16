# ruff: noqa: E501
"""A character's local voice id: the engine seam says what it offers, an unknown id falls back to the default with no error,
and the edit page shows the field only when the engine offers voices."""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np
from maipai_bot_host.speech import engines
from maipai_bot_host.speech.engines import SpokenSegment
from maipai_bot_host.speech.sherpa_engines import PiperTts


class OneVoice:
    """The fake engine the speech process uses: one voice, no choice."""

    voice_id = "local"

    def synthesize(self, text: str) -> Iterator[SpokenSegment]:
        yield SpokenSegment(text=text, samples=np.zeros(4, dtype=np.float32), sample_rate=16000)


class ManyVoices(OneVoice):
    voice_ids = ("amy", "ryan")

    def __init__(self) -> None:
        self.used = "amy"

    def select_voice(self, voice_id: str) -> None:
        self.used = voice_id


def test_an_engine_with_one_voice_offers_no_choice() -> None:
    assert engines.offered_voices(OneVoice()) == ()
    assert engines.offered_voices(PiperTts.__new__(PiperTts)) == ()


def test_the_engine_uses_the_named_voice_when_it_offers_it() -> None:
    engine = ManyVoices()
    assert engines.apply_character_voice(engine, "ryan") == "ryan"
    assert engine.used == "ryan"


def test_an_unknown_voice_id_keeps_the_default_with_no_error() -> None:
    engine = ManyVoices()
    assert engines.apply_character_voice(engine, "nobody") is None
    assert engines.apply_character_voice(engine, "") is None
    assert engines.apply_character_voice(engine, None) is None
    assert engine.used == "amy"


def test_a_one_voice_engine_keeps_its_voice_with_no_error() -> None:
    assert engines.apply_character_voice(OneVoice(), "amy") is None


