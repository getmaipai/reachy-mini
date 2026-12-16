#!/usr/bin/env python3
"""Echo residual measurement for the duplex conversation bench test.

Measures how much of the played reference survives in the processed mic
channel: echo return loss in dB, the estimated lag between the two taps,
and the normalized cross-correlation peak. Pure analysis on top of the
standard library wave reader plus numpy for the signal math.

Usage:
    python scripts/echo_measure.py REFERENCE.wav PROCESSED.wav

Prints one JSON line with lag_ms, erl_db and peak_correlation.
"""

from __future__ import annotations

import json
import math
import sys
import wave
from pathlib import Path

import numpy as np

# Search window for the lag estimate, in seconds.
MAX_LAG_S = 0.5
# Hard cap on the reported echo return loss, in dB.
ERL_CAP_DB = 120.0


def read_wav_mono(path: str | Path) -> tuple[np.ndarray, int]:
    """Read a WAV file and return (samples as float32 in [-1, 1], sample rate).

    Only 16-bit PCM is accepted. Multi-channel files are mixed down to mono
    by averaging the channels. Anything else raises ValueError.
    """
    path = Path(path)
    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2:
            raise ValueError(
                f"{path.name}: only 16-bit PCM WAV files are supported, "
                f"got {w.getsampwidth() * 8}-bit audio"
            )
        n_channels = w.getnchannels()
        rate = w.getframerate()
        raw = w.readframes(w.getnframes())

    data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    if n_channels > 1:
        usable = (len(data) // n_channels) * n_channels
        data = data[:usable].reshape(-1, n_channels).mean(axis=1)
    return data.astype(np.float32), rate


def rms_dbfs(x: np.ndarray) -> float:
    """Root-mean-square level of x in dBFS. Silence maps to a finite floor."""
    x = np.asarray(x, dtype=np.float64)
    if x.size == 0:
        return -120.0
    rms = float(np.sqrt(np.mean(x * x)))
    # Floor keeps silence finite instead of negative infinity.
    return 20.0 * math.log10(max(rms, 1e-6))


def _normalized_cross_correlation(
    reference: np.ndarray, processed: np.ndarray, max_lag: int
) -> tuple[int, float]:
    """Best lag (in samples) of processed behind reference, and its peak.

    Uses FFT cross-correlation with per-lag energy normalization so a quiet
    tail cannot dominate the peak. Returns (lag_samples, peak_correlation).
    """
    ref = np.asarray(reference, dtype=np.float64)
    proc = np.asarray(processed, dtype=np.float64)
    n_ref = len(ref)
    n_proc = len(proc)
    if n_ref == 0 or n_proc == 0:
        return 0, 0.0
    max_lag = min(max_lag, n_proc - 1)

    size = 1
    while size < n_ref + n_proc:
        size *= 2
    spec_ref = np.fft.rfft(ref, size)
    spec_proc = np.fft.rfft(proc, size)
    # c[k] = sum_n ref[n] * proc[n + k] for k in [0, max_lag]
    corr = np.fft.irfft(np.conj(spec_ref) * spec_proc, size)[: max_lag + 1]

    ref_sq = np.concatenate([[0.0], np.cumsum(ref * ref)])
    proc_sq = np.concatenate([[0.0], np.cumsum(proc * proc)])
    ks = np.arange(max_lag + 1)
    # Overlap for lag k has m_k samples: ref[0 : m_k] against proc[k : k + m_k].
    m = np.minimum(n_ref, n_proc - ks)
    energy_ref = ref_sq[m]
    energy_proc = proc_sq[ks + m] - proc_sq[ks]
    denom = np.sqrt(np.maximum(energy_ref * energy_proc, 1e-24))
    scores = corr / denom
    # Weight by overlap length so short late windows cannot win on noise.
    weights = m / float(m.max())
    weighted = scores * weights

    best = int(np.argmax(weighted))
    return best, float(scores[best])


def echo_return_loss_db(reference: np.ndarray, processed: np.ndarray) -> float:
    """Echo return loss in dB: 20*log10(rms(reference) / rms(processed)).

    The processed channel is aligned to the reference by cross-correlation
    before the ratio is taken. A fully silent processed channel reports the
    120 dB cap.
    """
    ref = np.asarray(reference, dtype=np.float64)
    proc = np.asarray(processed, dtype=np.float64)
    if ref.size == 0 or proc.size == 0:
        raise ValueError("reference and processed must both contain samples")

    lag, _peak = _normalized_cross_correlation(ref, proc, int(MAX_LAG_S * _rate_of(ref, proc)))
    m = min(len(ref), len(proc) - lag)
    ref_win = ref[:m]
    proc_win = proc[lag : lag + m]

    ref_rms = float(np.sqrt(np.mean(ref_win * ref_win)))
    proc_rms = float(np.sqrt(np.mean(proc_win * proc_win)))
    if proc_rms <= 1e-9:
        return ERL_CAP_DB
    return min(20.0 * math.log10(ref_rms / proc_rms), ERL_CAP_DB)


def _rate_of(reference: np.ndarray, processed: np.ndarray) -> int:
    """Sample rate guess used only to bound the lag search inside erl()."""
    # echo_return_loss_db has no rate argument, so fall back to a safe bound.
    return 16_000


def residual_report(
    reference: np.ndarray,
    processed: np.ndarray,
    rate: int,
    *,
    processed_rate: int | None = None,
) -> dict:
    """Residual report for one capture pair.

    Returns a dict with lag_ms (delay of processed behind reference),
    erl_db (echo return loss, capped at 120) and peak_correlation (the
    normalized cross-correlation peak at the best lag). Raises ValueError
    when the two channels come from different sample rates.
    """
    ref = np.asarray(reference, dtype=np.float64)
    proc = np.asarray(processed, dtype=np.float64)
    if ref.size == 0 or proc.size == 0:
        raise ValueError("reference and processed must both contain samples")
    other_rate = rate if processed_rate is None else processed_rate
    if other_rate != rate:
        raise ValueError(
            f"sample rates differ: reference is {rate} Hz but processed is "
            f"{other_rate} Hz; resample both to one rate before measuring"
        )

    max_lag = int(MAX_LAG_S * rate)
    lag, peak = _normalized_cross_correlation(ref, proc, max_lag)

    m = min(len(ref), len(proc) - lag)
    ref_win = ref[:m]
    proc_win = proc[lag : lag + m]
    ref_rms = float(np.sqrt(np.mean(ref_win * ref_win)))
    proc_rms = float(np.sqrt(np.mean(proc_win * proc_win)))
    if proc_rms <= 1e-9:
        erl = ERL_CAP_DB
    else:
        erl = min(20.0 * math.log10(ref_rms / proc_rms), ERL_CAP_DB)

    return {
        "lag_ms": round(lag / rate * 1000.0, 3),
        "erl_db": round(erl, 3),
        "peak_correlation": round(peak, 6),
    }


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: echo_measure.py REFERENCE.wav PROCESSED.wav", file=sys.stderr)
        return 2
    try:
        reference, ref_rate = read_wav_mono(argv[1])
        processed, proc_rate = read_wav_mono(argv[2])
        report = residual_report(reference, processed, ref_rate, processed_rate=proc_rate)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
