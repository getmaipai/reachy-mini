import numpy as np
import pytest
import sys
import types

import mic_array


def test_beams_from_daemon_values(monkeypatch):
    answers = {
        "AEC_AZIMUTH_VALUES": {"values": [1.92, 3.14, 0.69, 0.69]},
        "AEC_SPENERGY_VALUES": {"values": [0.1, 0.2, 0.3, 0.4]},
        "doa": {"angle": 1.0, "speech_detected": True},
        "full": {"head_pose": {"yaw": 0.2}},
    }
    monkeypatch.setattr(mic_array.MicArray, "_read", lambda self, name: answers[name])
    monkeypatch.setattr(mic_array.MicArray, "_read_state", lambda self: (answers["doa"], answers["full"]))
    monkeypatch.setitem(sys.modules, "home_client", types.SimpleNamespace(
        room_direction=lambda doa, full: float(doa["angle"]) - float(full["head_pose"]["yaw"])))
    got = mic_array.MicArray().beams()
    assert [x["kind"] for x in got] == ["focused", "focused", "free", "selected"]
    assert [x["bearing_deg"] for x in got] == pytest.approx([np.degrees(x - 0.2) for x in [1.92, 3.14, 0.69, 0.69]])
    assert [x["speech_energy"] for x in got] == [0.1, 0.2, 0.3, 0.4]


@pytest.mark.parametrize("bad", [None, {}, {"values": [1, 2]}, {"values": [1, 2, 3, "no"]}])
def test_no_daemon_answer_gives_none(monkeypatch, bad):
    monkeypatch.setattr(mic_array.MicArray, "_read", lambda self, name: bad)
    monkeypatch.setattr(mic_array.MicArray, "_read_state", lambda self: ({"angle": 1, "speech_detected": True}, {"head_pose": {"yaw": 0}}))
    assert mic_array.MicArray().beams() is None


def test_daemon_timeout_gives_none(monkeypatch):
    monkeypatch.setattr(mic_array.daemon_link, "get_json", lambda *args: (_ for _ in ()).throw(TimeoutError()))
    assert mic_array.MicArray().beams() is None


def test_raw_channel_levels_and_selected_beam_are_reported():
    samplerate = 16000
    levels = [-30.0, -40.0, -50.0, -60.0]
    t = np.arange(samplerate) / samplerate
    channels = [np.zeros_like(t), np.zeros_like(t)] + [10 ** (db / 20) * 32767 * np.sin(2 * np.pi * 440 * t) for db in levels]
    block = np.stack(channels, axis=1).astype(np.int16)
    obj = mic_array.MicArray()
    obj.feed(block)
    assert obj.mic_levels_dbfs() == pytest.approx([x - 3.0103 for x in levels], abs=0.5)
    obj.feed(np.zeros((100, 6), dtype=np.int16))
    assert obj.mic_levels_dbfs() == [-120.0] * 4
    obj.feed(np.zeros((100, 2), dtype=np.int16))
    assert obj.mic_levels_dbfs() is None


def test_a_beam_at_the_end_of_the_array_is_left_out_and_bearings_stay_in_range(monkeypatch):
    """Seen on the robot: one focused beam read 3.1415927 (the end of the line array) and every beam was lost with it."""
    import home_client
    answers = {
        "AEC_AZIMUTH_VALUES": {"values": [1.92, 3.1415927410125732, 0.69, 3.0]},
        "AEC_SPENERGY_VALUES": {"values": [0.1, 0.2, 0.3, 0.4]},
    }
    monkeypatch.setattr(mic_array.MicArray, "_read", lambda self, name: answers[name])
    monkeypatch.setattr(mic_array.MicArray, "_read_state", lambda self: (None, {"head_pose": {"yaw": -0.6}}))
    monkeypatch.setitem(sys.modules, "home_client", home_client)
    got = mic_array.MicArray().beams()
    assert [x["kind"] for x in got] == ["focused", "free", "selected"]
    assert all(-180.0 <= x["bearing_deg"] <= 180.0 for x in got)
