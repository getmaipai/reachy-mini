"""Lazy Reachy services for the shared brain and setup framework."""

from __future__ import annotations

import time
import wave
from pathlib import Path
from typing import Any


def load_config():
    from maipai_body.robot_config import load_config as load

    return load()


def pairing_path():
    from maipai_body.paths import default_pairing_path

    return default_pairing_path()


def load_spec_assets():
    from maipai_bot_host.link.assets import load_spec_assets as load

    return load()


def load_normalizer():
    from maipai_bot_host.speech.normalize import load_normalizer as load

    return load()


def resample_audio(*args):
    from maipai_bot_host.speech.tts_playback import resample_audio as resample

    return resample(*args)


def local_stt_types():
    from maipai_bot_host.speech.sherpa_engines import EngineUnavailable, MoonshineStt

    return EngineUnavailable, MoonshineStt


def local_tts_types():
    from maipai_bot_host.speech.sherpa_engines import EngineUnavailable, PiperTts

    return EngineUnavailable, PiperTts


def pack_tts(config):
    from maipai_bot_host.speech.local_speech import _pack_tts

    return _pack_tts(config)


def persona_text() -> str:
    return (
        "You are the robot named in Settings > Personalize > Name. "
        "Never say you are Claude, ChatGPT or any other assistant. "
        "Never say 'MaiPai' as your name or wake phrase."
    )


def time_speech(paths: dict[str, str]) -> dict[str, Any]:
    """Seconds for the speech to text on a real spoken clip from the model's own package and for the first sentence of text to speech, when the speech engines load.
    Returns {} when they do not (the page says the speech stages are timed on the first real turn)."""
    try:
        import numpy as np
        from maipai_bot_host.speech.sherpa_engines import MoonshineStt, PiperTts

        stt = MoonshineStt(paths["stt_model_dir"])
        tts = PiperTts("local", paths["tts_model"], paths["tts_tokens"], paths["tts_data_dir"])
        clip = Path(paths["stt_model_dir"]) / "test_wavs" / "0.wav"  # a real spoken sentence that ships in the model's package
        if clip.is_file():
            with wave.open(str(clip)) as handle:
                rate = handle.getframerate()
                samples = np.frombuffer(handle.readframes(handle.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        else:
            rate, samples = 16000, np.zeros(16000 * 3, dtype=np.float32)
        began = time.monotonic()
        text = stt.transcribe(samples, rate)
        stt_s = time.monotonic() - began
        began = time.monotonic()
        next(iter(tts.synthesize("Hello. This is a test.")), None)
        return {"stt_s": round(stt_s, 2), "stt_clip_s": round(len(samples) / rate, 1), "stt_heard": text[:60], "tts_first_sentence_s": round(time.monotonic() - began, 2)}
    except Exception:  # sherpa-onnx missing or a model that does not load: reported by the caller as untimed
        return {}
