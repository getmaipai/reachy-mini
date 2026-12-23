import json
import os

import numpy as np

import overheard_keeper as ok

LOUD = (np.ones(1280) * 3000).astype(np.int16)
QUIET = (np.ones(1280) * 20).astype(np.int16)


def keeper(tmp_path):
    return ok.Keeper(request=str(tmp_path / "req.json"), clip=str(tmp_path / "clip.pcm"), meta=str(tmp_path / "meta.json"))


def feed(k, blocks, start=100.0):
    for i, b in enumerate(blocks):
        k.add(b, start + i * ok.BLOCK_S + ok.BLOCK_S)
    return start + len(blocks) * ok.BLOCK_S


def ask(tmp_path, k, look_s, window_s=4.0, quiet=False):
    (tmp_path / "req.json").write_text(json.dumps({"look_started_s": look_s, "window_s": window_s, "quiet": quiet}))
    k.serve()
    meta = json.loads((tmp_path / "meta.json").read_text())
    pcm = (tmp_path / "clip.pcm").read_bytes() if (tmp_path / "clip.pcm").exists() else b""
    return meta, pcm


def test_speech_three_seconds_before_the_look_is_taken(tmp_path):
    k = keeper(tmp_path)
    end = feed(k, [QUIET] * 20 + [LOUD] * 12 + [QUIET] * 38)   # about 1 s of speech, then 3 s of quiet
    meta, pcm = ask(tmp_path, k, end)
    assert meta["ok"] is True and len(pcm) >= 12 * 1280 * 2
    assert meta["ended_ms_ago"] <= 4000 and meta["started_ms_ago"] > meta["ended_ms_ago"]


def test_speech_six_seconds_before_the_look_is_not(tmp_path):
    k = keeper(tmp_path)
    end = feed(k, [LOUD] * 12 + [QUIET] * 80)
    meta, pcm = ask(tmp_path, k, end)
    assert meta["ok"] is False and pcm == b""


def test_a_short_pause_inside_a_sentence_does_not_split_it(tmp_path):
    k = keeper(tmp_path)
    end = feed(k, [LOUD] * 6 + [QUIET] * 2 + [LOUD] * 6)
    meta, pcm = ask(tmp_path, k, end)
    assert meta["ok"] is True and len(pcm) >= 14 * 1280 * 2


def test_quiet_hours_take_nothing_and_clean_up(tmp_path):
    k = keeper(tmp_path)
    end = feed(k, [LOUD] * 12)
    meta, pcm = ask(tmp_path, k, end, quiet=True)
    assert meta["ok"] is False and pcm == b""


def test_memory_holds_twelve_seconds_at_most(tmp_path):
    k = keeper(tmp_path)
    feed(k, [LOUD] * 400)
    assert len(k.audio) * ok.BLOCK_S <= 12.2


def test_no_request_no_files(tmp_path):
    k = keeper(tmp_path)
    feed(k, [LOUD] * 12)
    k.serve()
    assert not os.path.exists(tmp_path / "meta.json")
