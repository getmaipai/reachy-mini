"""Tests for the echo residual measurement tool (scripts/echo_measure.py).

Synthetic signals only: everything is generated in-process so the numbers
are exact and the suite stays deterministic.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from echo_measure import (  # noqa: E402
    echo_return_loss_db,
    read_wav_mono,
    residual_report,
    rms_dbfs,
)

RATE = 16_000


def _tone(seconds: float, freq: float = 440.0, amp: float = 0.5, rate: int = RATE) -> np.ndarray:
    t = np.arange(int(seconds * rate), dtype=np.float64) / rate
    return (amp * np.sin(2.0 * math.pi * freq * t)).astype(np.float32)


def _speechlike(seconds: float, rate: int = RATE) -> np.ndarray:
    """Sum of inharmonic tones: broadband enough for a unique lag peak."""
    t = np.arange(int(seconds * rate), dtype=np.float64) / rate
    out = np.zeros_like(t)
    for i, freq in enumerate((311.0, 523.0, 839.0, 1301.0)):
        out += np.sin(2.0 * math.pi * freq * t + 0.7 * i)
    return (out / 4.0).astype(np.float32)


def _write_wav(path: Path, channels: list[np.ndarray], rate: int) -> None:
    """Write interleaved 16-bit PCM from per-channel float arrays in [-1, 1]."""
    n = min(len(c) for c in channels)
    frames = bytearray()
    for i in range(n):
        for ch in channels:
            value = int(max(-32768, min(32767, round(float(ch[i]) * 32767))))
            frames += value.to_bytes(2, "little", signed=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(len(channels))
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(frames)


def _delay(x: np.ndarray, ms: float, rate: int = RATE) -> np.ndarray:
    d = int(round(ms * rate / 1000.0))
    return np.concatenate([np.zeros(d, dtype=x.dtype), x]).astype(x.dtype)


def test_read_wav_mono_mixes_stereo_and_keeps_rate(tmp_path: Path) -> None:
    left = _tone(0.1, amp=0.8)
    right = _tone(0.1, amp=0.4)
    path = tmp_path / "stereo.wav"
    _write_wav(path, [left, right], RATE)
    samples, rate = read_wav_mono(path)
    assert rate == RATE
    assert samples.dtype == np.float32
    assert len(samples) == len(left)
    expected = ((left + right) / 2.0).astype(np.float32)
    assert np.allclose(samples, expected, atol=1e-3)


def test_read_wav_mono_rejects_non_16bit(tmp_path: Path) -> None:
    path = tmp_path / "eight_bit.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(RATE)
        w.writeframes(bytes([128] * 100))
    with pytest.raises(ValueError):
        read_wav_mono(path)


def test_rms_dbfs_known_sine() -> None:
    x = _tone(0.5, amp=0.5)
    # rms of a 0.5 amplitude sine is 0.5 / sqrt(2), about -6.02 dBFS
    assert rms_dbfs(x) == pytest.approx(20.0 * math.log10(0.5 / math.sqrt(2.0)), abs=0.05)


def test_rms_dbfs_silence_is_finite() -> None:
    x = np.zeros(1000, dtype=np.float32)
    value = rms_dbfs(x)
    assert math.isfinite(value)


def test_erl_and_lag_for_delayed_scaled_copy() -> None:
    reference = _speechlike(0.5)
    processed = (_delay(reference, 80.0) * 0.1).astype(np.float32)
    report = residual_report(reference, processed, RATE)
    assert report["lag_ms"] == pytest.approx(80.0, abs=5.0)
    assert report["erl_db"] == pytest.approx(20.0, abs=1.0)
    assert -1.0 <= report["peak_correlation"] <= 1.0
    assert report["peak_correlation"] > 0.9


def test_erl_direct_function_matches_report() -> None:
    reference = _speechlike(0.4)
    processed = (_delay(reference, 120.0) * 0.05).astype(np.float32)
    direct = echo_return_loss_db(reference, processed)
    report = residual_report(reference, processed, RATE)
    assert direct == pytest.approx(report["erl_db"], abs=0.01)


def test_silent_processed_caps_erl_at_120() -> None:
    reference = _speechlike(0.3)
    processed = np.zeros_like(reference)
    report = residual_report(reference, processed, RATE)
    assert report["erl_db"] == pytest.approx(120.0)
    assert math.isfinite(report["erl_db"])


def test_mismatched_rates_raise_value_error() -> None:
    reference = _tone(0.2)
    processed = _tone(0.2, rate=48_000)
    with pytest.raises(ValueError):
        residual_report(reference, processed, RATE, processed_rate=48_000)


def test_second_talker_does_not_move_the_lag() -> None:
    reference = _speechlike(0.5)
    talker_b = _tone(0.5, freq=1200.0, amp=0.4)
    delayed = _delay(reference, 80.0)
    tail = np.zeros(len(delayed) - len(talker_b), dtype=np.float32)
    processed = (delayed * 0.1 + np.concatenate([talker_b, tail])).astype(np.float32)
    clean = residual_report(reference, _delay(reference, 80.0) * 0.1, RATE)
    mixed = residual_report(reference, processed, RATE)
    assert abs(mixed["lag_ms"] - clean["lag_ms"]) <= 10.0


def test_cli_prints_one_json_line(tmp_path: Path) -> None:
    reference = _speechlike(0.3)
    processed = (_delay(reference, 80.0) * 0.1).astype(np.float32)
    ref_path = tmp_path / "reference.wav"
    proc_path = tmp_path / "processed.wav"
    _write_wav(ref_path, [reference], RATE)
    _write_wav(proc_path, [processed], RATE)
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "echo_measure.py"), str(ref_path), str(proc_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload["lag_ms"] == pytest.approx(80.0, abs=5.0)
    assert payload["erl_db"] == pytest.approx(20.0, abs=1.0)
