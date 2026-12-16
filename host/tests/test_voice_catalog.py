# ruff: noqa: E501
"""The pinned voice catalog, the on-demand voice download and a downloaded voice reaching the speech engine without a restart (fake downloader and fake synthesizer, no network)."""

from __future__ import annotations

import hashlib
import io
import tarfile
import threading
from pathlib import Path
from types import SimpleNamespace

from maipai_bot_host.brain_setup import catalog
from maipai_bot_host.brain_setup.voice_install import MESSAGES, VoiceInstaller
from maipai_bot_host.speech import piper_voices
from maipai_bot_host.speech.engines import apply_character_voice

DEFAULT = "en_US-ljspeech-medium"


# ---- the pinned catalog -------------------------------------------------------------------------------------------------
def test_catalog_entries_are_well_formed() -> None:
    assert 4 <= len(catalog.VOICES) <= 6
    for stem, item in catalog.VOICES.items():
        assert item.id == stem and piper_voices.describe(stem)[1], stem
        assert len(item.sha256) == 64 and set(item.sha256) <= set("0123456789abcdef")
        assert item.size > 0 and item.license.strip() and item.url.startswith("https://") and item.url.endswith(f"vits-piper-{stem}-int8.tar.bz2")
        assert item.kind == "archive"
    languages = [piper_voices.language_and_quality(s)[0] for s in catalog.VOICES]
    assert languages.count("English (US)") >= 2 and languages.count("English (UK)") >= 1
    assert len({i.sha256 for i in catalog.VOICES.values()}) == len(catalog.VOICES)


def test_no_voice_with_a_license_that_forbids_household_download_is_listed() -> None:
    for item in catalog.VOICES.values():
        low = item.license.lower()
        assert "nc" not in low.replace("cc by-sa", "").split() and "non-commercial" not in low and "research" not in low and "all rights reserved" not in low


def test_the_default_voice_is_not_a_download() -> None:
    assert DEFAULT not in catalog.VOICES


# ---- a fake package and a fake downloader ---------------------------------------------------------------------------------
def _archive(stem: str, *, with_espeak: bool = True, skip: str = "") -> bytes:
    top = f"vits-piper-{stem}-int8/"
    files = {top + f"{stem}.onnx": b"model", top + f"{stem}.onnx.json": b"{}", top + "tokens.txt": b"_ 0\n", top + "MODEL_CARD": b"* License: CC0\n"}
    if with_espeak:
        files[top + "espeak-ng-data/voices"] = b"v"
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:bz2") as tar:
        for name, data in files.items():
            if skip and name.endswith(skip):
                continue
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


def _item(stem: str, data: bytes, license: str = "CC0") -> catalog.Item:
    return catalog.Item(stem, "Piper voice " + stem, "https://example.invalid/" + stem, hashlib.sha256(data).hexdigest(), len(data), "archive", "tts-voices", license, "example.invalid")


class _Net:
    """A downloader that serves the given bytes and counts its calls."""

    def __init__(self, data: bytes) -> None:
        self.data, self.calls = data, 0
        self.gate: threading.Event | None = None

    def __call__(self, url, dest, progress, stop):
        self.calls += 1
        if self.gate is not None:
            self.gate.wait(5)
            if stop.is_set():
                from maipai_bot_host.brain_setup.installer import Stopped

                raise Stopped()
        dest.write_bytes(self.data)
        progress(len(self.data))


def _folder(tmp_path: Path) -> Path:
    folder = tmp_path / "tts"
    (folder / "espeak-ng-data").mkdir(parents=True)
    (folder / f"{DEFAULT}.onnx").write_bytes(b"x")
    (folder / "tokens.txt").write_text("_ 0\n")
    return folder


def _installer(folder: Path, data: bytes, stem="en_US-joe-medium", disk=10**12):
    net = _Net(data)
    item = _item(stem, data)
    return VoiceInstaller(lambda: folder, downloader=net, free_disk=lambda _f: disk, voices={stem: item}), net


def test_a_download_is_verified_unpacked_and_offered(tmp_path) -> None:
    folder = _folder(tmp_path)
    installer, net = _installer(folder, _archive("en_US-joe-medium"))
    assert installer.start("en_US-joe-medium", wait=True) == {"ok": True}
    assert net.calls == 1 and installer.state()["state"] == "ready" and installer.state()["percent"] == 100
    assert {p.name for p in folder.iterdir()} >= {"en_US-joe-medium.onnx", "en_US-joe-medium.onnx.json", "en_US-joe-medium.tokens.txt", "en_US-joe-medium.MODEL_CARD"}
    assert not (folder / ".voice-partial").exists()
    assert "en_US-joe-medium" in {v.id for v in piper_voices.scan(folder)}
    assert installer.start("en_US-joe-medium")["code"] == "installed" and net.calls == 1


def test_a_voice_that_does_not_match_its_pin_is_thrown_away(tmp_path) -> None:
    folder = _folder(tmp_path)
    good = _archive("en_US-joe-medium")
    installer, net = _installer(folder, good)
    net.data = good[:-5] + b"xxxxx"  # same size, other bytes
    installer.start("en_US-joe-medium", wait=True)
    assert installer.state()["state"] == "failed" and installer.state()["message"] == MESSAGES["checksum"]
    assert not (folder / "en_US-joe-medium.onnx").exists() and not (folder / ".voice-partial").exists()


def test_a_package_missing_a_file_installs_nothing(tmp_path) -> None:
    folder = _folder(tmp_path)
    installer, _ = _installer(folder, _archive("en_US-joe-medium", skip="tokens.txt"))
    installer.start("en_US-joe-medium", wait=True)
    assert installer.state()["code"] == "package" and not (folder / "en_US-joe-medium.onnx").exists()


def test_stop_removes_the_partial_download(tmp_path) -> None:
    folder = _folder(tmp_path)
    installer, net = _installer(folder, _archive("en_US-joe-medium"))
    net.gate = threading.Event()
    assert installer.start("en_US-joe-medium")["ok"]
    assert installer.start("en_US-joe-medium")["code"] == "busy"
    installer.stop()
    net.gate.set()
    installer._thread.join(5)
    assert installer.state()["state"] == "stopped" and not (folder / ".voice-partial").exists() and not (folder / "en_US-joe-medium.onnx").exists()


def test_refusals_are_plain_and_start_nothing(tmp_path) -> None:
    folder = _folder(tmp_path)
    installer, net = _installer(folder, _archive("en_US-joe-medium"), disk=1000)
    assert installer.start("en_US-nobody-medium")["code"] == "unknown"
    assert installer.start("en_US-joe-medium")["code"] == "disk"
    none = VoiceInstaller(lambda: None, downloader=net, voices=installer._voices)
    assert none.start("en_US-joe-medium")["code"] == "no_speech"
    assert net.calls == 0
    for code, text in MESSAGES.items():
        assert text.endswith(".") and "\u2014" not in text, code


def test_a_missing_espeak_folder_comes_with_the_first_voice(tmp_path) -> None:
    folder = tmp_path / "tts"
    folder.mkdir()
    installer, _ = _installer(folder, _archive("en_US-joe-medium"))
    installer.start("en_US-joe-medium", wait=True)
    assert (folder / "espeak-ng-data" / "voices").is_file() and installer.state()["state"] == "ready"


# ---- the engine takes a downloaded voice without a restart -----------------------------------------------------------------
def _fake_sherpa(monkeypatch, spoken):
    from maipai_bot_host.speech import sherpa_engines as se

    class Tts:
        num_speakers = 1

        def __init__(self, config):
            self.model = config["model"]

        def generate(self, text, sid, speed):
            spoken.append(Path(self.model).name)
            return SimpleNamespace(samples=[0.0] * 10, sample_rate=16000)

    fake = SimpleNamespace(
        OfflineTtsVitsModelConfig=lambda **k: k, OfflineTtsModelConfig=lambda **k: {"model": k["vits"]["model"]}, OfflineTtsConfig=lambda **k: k["model"], OfflineTts=Tts
    )
    monkeypatch.setattr(se, "_sherpa", lambda: fake)
    return se


def test_a_downloaded_voice_takes_effect_on_the_next_reply_without_a_restart(monkeypatch, tmp_path) -> None:
    spoken: list[str] = []
    se = _fake_sherpa(monkeypatch, spoken)
    folder = _folder(tmp_path)
    (folder / f"{DEFAULT}.tokens.txt").write_text("_ 0\n")
    engine = se.PiperTts("local", folder / f"{DEFAULT}.onnx", folder / f"{DEFAULT}.tokens.txt", folder / "espeak-ng-data", folder)
    assert engine.voice_ids == ()  # one voice so far
    assert apply_character_voice(engine, "en_US-joe-medium") is None
    list(engine.synthesize("Hello."))
    assert spoken[-1] == f"{DEFAULT}.onnx"
    installer, _ = _installer(folder, _archive("en_US-joe-medium"))
    installer.start("en_US-joe-medium", wait=True)
    assert "en_US-joe-medium" in engine.voice_ids
    assert apply_character_voice(engine, "en_US-joe-medium") == "en_US-joe-medium"  # the unit's saved pick, read at the next reply
    list(engine.synthesize("Hello."))
    assert spoken[-1] == "en_US-joe-medium.onnx"
    list(engine.synthesize_voice("A sample.", DEFAULT))  # a test sample in another voice leaves the reply voice alone
    assert spoken[-1] == f"{DEFAULT}.onnx"
    list(engine.synthesize("Hello again."))
    assert spoken[-1] == "en_US-joe-medium.onnx"


