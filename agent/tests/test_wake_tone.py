"""Pollen's own wake tone stays: a muted copy is replaced by the original, checked against the package record, and no file is edited in place."""
import base64
import hashlib
import os
import wave

import agent_service


def wav(path, loud):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes((b"\x10\x20" if loud else b"\x00\x00") * 400)


def record_line(path):
    digest = base64.urlsafe_b64encode(hashlib.sha256(open(path, "rb").read()).digest()).rstrip(b"=").decode()
    return f"reachy_mini/assets/wake_up.wav,sha256={digest},{os.path.getsize(path)}\n"


def setup(tmp_path, original_loud=True):
    keep = tmp_path / "keep.wav"
    wav(keep, original_loud)
    site = tmp_path / "site"
    asset_dir = site / "reachy_mini" / "assets"
    asset_dir.mkdir(parents=True)
    asset = asset_dir / "wake_up.wav"
    wav(asset, False)   # the muted file the old kit left
    cache = tmp_path / "cache.wav"
    os.link(asset, cache)   # the uv cache's hard link
    dist = site / "reachy_mini-1.0.dist-info"
    dist.mkdir()
    (dist / "RECORD").write_text(record_line(keep))
    return keep, asset, cache


def test_restores_a_muted_asset_from_the_original(tmp_path):
    keep, asset, cache = setup(tmp_path)
    notes = []
    assert agent_service.restore_wake_sound([str(asset)], str(keep), note=notes.append) == 1
    assert asset.read_bytes() == keep.read_bytes()
    assert cache.read_bytes() != keep.read_bytes()   # the hard link was broken, not written through


def test_a_silent_original_is_never_used(tmp_path):
    keep, asset, _ = setup(tmp_path, original_loud=False)
    before = asset.read_bytes()
    notes = []
    assert agent_service.restore_wake_sound([str(asset)], str(keep), note=notes.append) == 0
    assert asset.read_bytes() == before and notes


def test_an_original_that_does_not_match_the_record_is_refused(tmp_path):
    keep, asset, _ = setup(tmp_path)
    other = tmp_path / "other.wav"
    wav(other, True)
    with wave.open(str(other), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"\x33\x44" * 500)
    notes = []
    assert agent_service.restore_wake_sound([str(asset)], str(other), note=notes.append) == 0
    assert any("record" in n for n in notes)


def test_an_intact_asset_is_left_alone(tmp_path):
    keep, asset, _ = setup(tmp_path)
    agent_service.restore_wake_sound([str(asset)], str(keep), note=lambda m: None)
    mtime = os.stat(asset).st_ino
    assert agent_service.restore_wake_sound([str(asset)], str(keep), note=lambda m: None) == 0
    assert os.stat(asset).st_ino == mtime
