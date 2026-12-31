"""Read-only measurements from Reachy Mini's microphone array."""
import math
import struct
import time

import daemon_link

RATE = 16000
CHANNELS = 6
# Channels 0 and 1 are assumed processed outputs; channels 2 to 5 are assumed raw microphones.
# Confirm this ordering with a tap test before using the levels as microphone identities.
RAW_CHANNELS = (2, 3, 4, 5)
READ_INTERVAL_S = 0.2
READ_TIMEOUT_S = 0.3
BEAM_KINDS = ("focused", "focused", "free", "selected")
PARAMETER_URL = daemon_link.url() + "/api/audio/config/parameter/{}"
FULL_URL = daemon_link.url() + "/api/state/full"


class MicArray:
    """Cached scalar telemetry and the newest raw six-channel capture block."""

    def __init__(self):
        self._cache = {}
        self._block = None

    def _read(self, name):
        now = time.monotonic()
        cached = self._cache.get(name)
        if cached is not None and now - cached[0] < READ_INTERVAL_S:
            return cached[1]
        try:
            value = daemon_link.get_json(PARAMETER_URL.format(name), READ_TIMEOUT_S)
        except Exception:
            self._cache.pop(name, None)
            return None
        self._cache[name] = (now, value)
        return value

    def _state_value(self, name):
        now = time.monotonic()
        cached = self._cache.get(name)
        if cached is not None and now - cached[0] < READ_INTERVAL_S:
            return cached[1]
        url = FULL_URL if name == "__full__" else daemon_link.url() + "/api/state/doa"
        try:
            value = daemon_link.get_json(url, READ_TIMEOUT_S)
        except Exception:
            self._cache.pop(name, None)
            return None
        self._cache[name] = (now, value)
        return value

    def _read_state(self):
        return self._state_value("__doa__"), self._state_value("__full__")

    def beams(self) -> list[dict] | None:
        angles = self._read("AEC_AZIMUTH_VALUES")
        energies = self._read("AEC_SPENERGY_VALUES")
        _, full = self._read_state()
        try:
            av, ev = angles["values"], energies["values"]
            if len(av) != 4 or len(ev) != 4 or not all(_number(x) for x in av + ev):
                return None
            from home_client import room_direction
            result = []
            for angle, energy, kind in zip(av, ev, BEAM_KINDS):
                bearing = room_direction({"angle": float(angle), "speech_detected": True}, full)
                if bearing is None:
                    continue   # a beam pinned at the end of the array (0 or pi) has no usable direction; the other beams still count
                result.append({"bearing_deg": (math.degrees(bearing) + 180.0) % 360.0 - 180.0, "speech_energy": float(energy), "kind": kind})   # wrapped to -180..180, the range the shared record accepts
            return result
        except (KeyError, TypeError, ValueError, OverflowError):
            return None

    def feed(self, block):
        """Keep a copy of the latest raw interleaved S16_LE capture block."""
        try:
            if isinstance(block, (bytes, bytearray, memoryview)):
                if len(block) % (CHANNELS * 2):
                    self._block = None
                    return
                self._block = bytes(block)
            else:
                rows = list(block)
                if any(len(row) != CHANNELS for row in rows):
                    self._block = None
                    return
                self._block = tuple(tuple(int(v) for v in row) for row in rows)
        except (TypeError, ValueError, OverflowError):
            self._block = None

    def mic_levels_dbfs(self) -> list[float] | None:
        if self._block is None:
            return None
        try:
            if isinstance(self._block, bytes):
                count = len(self._block) // (CHANNELS * 2)
                if not count:
                    return None
                samples = struct.iter_unpack("<6h", self._block)
                sums = [0.0] * len(RAW_CHANNELS)
                for row in samples:
                    for i, channel in enumerate(RAW_CHANNELS):
                        sums[i] += row[channel] * row[channel]
            else:
                count = len(self._block)
                if not count:
                    return None
                sums = [sum(row[channel] ** 2 for row in self._block) for channel in RAW_CHANNELS]
            out = []
            for total in sums:
                rms = math.sqrt(total / count) / 32768.0
                out.append(-120.0 if rms <= 1e-6 else max(-120.0, 20.0 * math.log10(rms)))
            return out
        except (TypeError, ValueError, OverflowError, struct.error):
            return None


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))
