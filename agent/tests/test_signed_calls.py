"""Every call to Home renews a lapsed sign-in once, and the token file is private from its first byte."""
import io
import os
import stat
import types
import urllib.error
import urllib.request

import announce
import home_client
import home_pair
import home_pulse
import home_report
import media_words


class Session:
    def __init__(self):
        self.cookie, self.signed = "s=old", 0
        self.base = "http://192.0.2.20:8787"
        self.ports = types.SimpleNamespace(base_for=lambda role: self.base)

    def sign_in(self):
        if not self.cookie:
            self.signed += 1
            self.cookie = "s=new"
        return self.cookie


class Reply(io.BytesIO):
    status = 200


def lapsed_once(monkeypatch):
    seen = []

    def send(request, timeout=None, context=None):
        seen.append(request.get_header("Cookie"))
        if request.get_header("Cookie") == "s=old":
            raise urllib.error.HTTPError(request.full_url, 401, "no", {}, None)
        return Reply(b"ok")

    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: types.SimpleNamespace(open=send))
    monkeypatch.setattr(urllib.request, "urlopen", send)
    monkeypatch.setattr(home_pair, "ssl_context", lambda: None)
    return seen


def test_each_caller_renews_once(monkeypatch):
    def media(session):
        home = media_words.Home.__new__(media_words.Home)
        home.voice, home.pair = session, home_pair
        assert home.call() == (200, b"ok")

    callers = {
        "announce": lambda s: announce.fetch(s, "hello"),
        "pulse": lambda s: home_pulse.Sender(s)._request(b"{}"),
        "report": lambda s: home_report.Reporter(s, lambda: {})._put(b"{}"),
        "media words": media,
        "check in": lambda s: home_client.HomeVoice.check_in(client(s)),
        "asset": lambda s: home_client.HomeVoice._get_asset(client(s), "/api/x"),
        "clip": lambda s: home_client.HomeVoice._post_clip(client(s), "r1", b"pcm"),
    }
    def client(session):
        session.session_running = False
        return session

    monkeypatch.setattr(home_client, "local_ip", lambda base: None)
    monkeypatch.setattr(home_client, "signal_level", lambda **kw: None)
    for name, call in callers.items():
        seen, session = lapsed_once(monkeypatch), Session()
        call(session)
        assert seen == ["s=old", "s=new"] and session.signed == 1, name


def test_the_token_is_never_readable_by_others(monkeypatch, tmp_path):
    modes = []
    real = os.replace

    def replace(source, target):
        modes.append(stat.S_IMODE(os.stat(source).st_mode))
        real(source, target)

    monkeypatch.setattr(os, "replace", replace)
    path = home_pair.save_token("t0ken", tmp_path / "config" / "token")
    home_pair.keep_backup(path)
    assert modes == [0o600, 0o600]
