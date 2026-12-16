# ruff: noqa: E501
"""The Voice page's list rows, routes and test sentence (a fake synthesizer, a fake robot link and a fake downloader, no network)."""

from __future__ import annotations

import base64
import json
from types import SimpleNamespace

import pytest
from maipai_bot_host.voice_picker import MAX_TEXT, TEST_GAP_S, VoicePicker
from test_voice_catalog import DEFAULT, _archive, _folder, _installer


def _picker(folder, *, link=None, clock=None, data=None, tts_url=None):
    installer, net = _installer(folder, data or _archive("en_US-joe-medium"))
    llm = SimpleNamespace(tts_url=tts_url, tts_model=str(folder / f"{DEFAULT}.onnx"), tts_voices_dir=None, tts_voices=[])
    return VoicePicker(llm=lambda: llm, voice_link=lambda: link, installer=installer, clock=clock or (lambda: 100.0)), net


def test_nothing_downloads_until_a_click(tmp_path) -> None:
    folder = _folder(tmp_path)
    installer, net = _installer(folder, _archive("en_US-joe-medium"))
    picker = VoicePicker(llm=lambda: SimpleNamespace(tts_url=None, tts_model=str(folder / f"{DEFAULT}.onnx"), tts_voices_dir=None), voice_link=lambda: None, installer=installer)
    for _ in range(3):
        picker.view()
    assert net.calls == 0 and installer.state()["state"] == "idle"






# ---- the test sentence ---------------------------------------------------------------------------------------------------
class _Link:
    def __init__(self, why="", device="aa:01"):
        self.why, self.device, self.said, self.wavs = why, device, [], []

    def reaction_state(self, unit=None):
        return (None if self.why == "not_connected" else (unit or self.device)), self.why

    def say_text(self, text, device=None, voice=None):
        self.said.append((text, device, voice))
        return True

    def voice_sample_wav(self, text, voice, unit, seconds):
        self.wavs.append((text, voice, unit, seconds))
        return b"RIFFfake"






def test_the_test_is_limited_to_one_every_three_seconds(tmp_path) -> None:
    folder = _folder(tmp_path)
    now = [100.0]
    picker, _ = _picker(folder, link=_Link(), clock=lambda: now[0])
    assert picker.test({})[0] == 200
    now[0] += TEST_GAP_S - 1
    status, out = picker.test({})
    assert status == 429 and out["code"] == "rate" and 0 < out["retry_after"] <= TEST_GAP_S
    now[0] += 1.5
    assert picker.test({})[0] == 200


def test_text_is_capped_and_an_unknown_voice_refused(tmp_path) -> None:
    folder = _folder(tmp_path)
    link = _Link()
    now = [0.0]
    picker, _ = _picker(folder, link=link, clock=lambda: now[0])
    assert picker.test({"text": "x" * (MAX_TEXT + 1)})[1]["code"] == "long"
    now[0] += 10
    assert picker.test({"text": "x" * MAX_TEXT})[0] == 200
    now[0] += 10
    status, out = picker.test({"voice": "en_US-joe-medium"})  # not installed yet
    assert status == 400 and out["code"] == "voice_unknown" and link.said[-1][0] == "x" * MAX_TEXT


@pytest.mark.parametrize("why", ["muted", "busy"])
def test_the_test_is_refused_while_muted_or_speaking(tmp_path, why) -> None:
    link = _Link(why)
    picker, _ = _picker(_folder(tmp_path), link=link)
    status, out = picker.test({"voice": DEFAULT})
    assert status == 409 and out["code"] == why and out["error"].endswith(".") and not link.said and "preview" not in out


def test_an_offline_robot_gets_a_wav_for_the_browser(tmp_path) -> None:
    link = _Link("not_connected")
    picker, _ = _picker(_folder(tmp_path), link=link)
    status, out = picker.test({"voice": DEFAULT, "text": "Hello."})
    assert status == 409 and out["error"] == "The robot is not connected. Connect it, then try again."
    assert base64.b64decode(out["preview"]["wav_b64"]) == b"RIFFfake" and link.wavs == [("Hello.", DEFAULT, None, 5.0)] and not link.said


def test_no_link_at_all_is_not_connected_with_no_preview(tmp_path) -> None:
    picker, _ = _picker(_folder(tmp_path), link=None)
    status, out = picker.test({})
    assert status == 409 and out["code"] == "not_connected" and "preview" not in out


# ---- the routes ----------------------------------------------------------------------------------------------------------
def _backend(tmp_path, monkeypatch, link):
    from maipai_body.settings_page import SettingsBackend

    folder = _folder(tmp_path)
    toml = tmp_path / "robot.toml"
    toml.write_text(f'brain = "llm"\n[llm]\nurl = "http://127.0.0.1:8081"\nmodel = "m"\ntts_model = "{folder / (DEFAULT + ".onnx")}"\n', encoding="utf-8")
    backend = SettingsBackend()
    backend.brain_setup = SimpleNamespace(config_path=toml)
    backend.voice_picker._link = lambda: link
    installer, net = _installer(folder, _archive("en_US-joe-medium"))
    backend.voice_picker.installer = installer
    return backend, folder, net


def test_the_routes_are_for_the_local_administrator_only(tmp_path, monkeypatch) -> None:
    backend, _, net = _backend(tmp_path, monkeypatch, _Link())
    assert backend.route_get("/api/reachy-mini/voices", "en", False)[0] == 403
    for path in ("/api/reachy-mini/voices/download", "/api/reachy-mini/voices/stop", "/api/reachy-mini/voice/test"):
        assert backend.route_post(path, {"id": "en_US-joe-medium"}, False)[0] == 403
    assert net.calls == 0


def test_the_routes_list_download_and_test(tmp_path, monkeypatch) -> None:
    link = _Link()
    backend, folder, net = _backend(tmp_path, monkeypatch, link)
    status, _, payload = backend.route_get("/api/reachy-mini/voices", "en", True)
    view = json.loads(payload)
    assert status == 200 and view["kind"] == "built_in" and view["default"] == DEFAULT and net.calls == 0
    assert backend.route_post("/api/reachy-mini/voices/download", {"id": "nope"}, True)[0] == 400
    assert backend.route_post("/api/reachy-mini/voices/download", {"id": "en_US-joe-medium"}, True) == (200, {"ok": True})
    backend.voice_picker.installer._thread.join(5)
    assert json.loads(backend.route_get("/api/reachy-mini/voices", "en", True)[2])["download"]["state"] == "ready" and (folder / "en_US-joe-medium.onnx").is_file()
    status, out = backend.route_post("/api/reachy-mini/voice/test", {"voice": "en_US-joe-medium"}, True)
    assert status == 200 and link.said[0][2] == "en_US-joe-medium"
    assert backend.route_post("/api/reachy-mini/voices/stop", {}, True) == (200, {"ok": True})


# ---- the page ------------------------------------------------------------------------------------------------------------
def _asked() -> list[str]:
    import re

    from maipai_body import settings_ui_p_voice

    block = settings_ui_p_voice.JS[settings_ui_p_voice.JS.index("async function voiceBlock") : settings_ui_p_voice.JS.index("PAGE2.voice=")]
    return sorted(set(re.findall(r"\bT\('((?:[^'\\]|\\.)+)'\)", block)) - {"net_error"})


def test_the_page_lists_installed_voices_with_test_play_and_download_buttons() -> None:
    from maipai_body import settings_ui_p_voice

    js = settings_ui_p_voice.JS
    for needle in ("class:'vpr'+(sel?' sel':'')", "/api/reachy-mini/voices", "/api/reachy-mini/voices/download", "/api/reachy-mini/voices/stop", "/api/reachy-mini/voice/test", "T('Test voice')", "T('Play')", "T('In use')", "T('Download {size}')", "vpplay", "vptest", "'audio'"):
        assert needle in js, needle
    assert "Preview" not in js  # the old single Preview button is gone


def test_every_new_sentence_is_translated_in_all_thirteen_languages() -> None:
    from maipai_bot_host import i18n, i18n_tier1
    from maipai_bot_host.brain_setup.voice_install import MESSAGES as install_messages

    sentences = set(_asked()) | set(install_messages.values())
    assert len(sentences) > 25
    for code in i18n.SUPPORTED:
        for text in sentences:
            assert text in i18n.CATALOG[code], (code, text)
    for code in i18n_tier1.CODES:
        drafted = i18n_tier1.load(code)
        for text in sentences:
            assert drafted.get(text), (code, text)
            assert "\u2014" not in drafted[text]
    for text in sentences:
        assert "\u2014" not in text


