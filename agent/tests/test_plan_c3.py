"""Plan row C3: every signed-in call to Home renews a lapsed sign-in once, and the token is private from its first write."""
import io
import os
import stat
import urllib.error
import urllib.request

import pytest

import announce
import home_client
import home_pair
import home_pulse
import home_report
import media_words


class Reply(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class Home:
    """Refuses the first call with 401, as a lapsed sign-in does, then answers."""

    def __init__(self, refusals=1):
        self.refusals, self.cookies = refusals, []

    def open(self, request, timeout=None):
        self.cookies.append(request.get_header("Cookie"))
        if len(self.cookies) <= self.refusals:
            raise urllib.error.HTTPError(request.full_url, 401, "no", {}, None)
        return Reply(b"ok")


class Ports:
    def base_for(self, role):
        return "http://192.0.2.20:8787"


class Session:
    base = "http://192.0.2.20:8787"
    ports = Ports()

    def __init__(self):
        self.cookie, self.sign_ins = "session=old", 0

    def sign_in(self):
        self.sign_ins += 1
        self.cookie = "session=new"
        return self.cookie


def voice():
    session = home_client.HomeVoice.__new__(home_client.HomeVoice)
    session.cookie, session.signed = "session=old", 0
    session.base, session.ports, session.session_running = Session.base, Ports(), False

    def sign_in():
        session.signed += 1
        session.cookie = "session=new"
        return session.cookie

    session.sign_in = sign_in
    return session


def words(session):
    client = media_words.Home.__new__(media_words.Home)
    client.voice, client.pair = session, home_pair
    return client


CALLERS = {
    "announce": lambda s: announce.fetch(s, "Hello."),
    "pulse": lambda s: home_pulse.Sender(s)._request(b"{}"),
    "state report": lambda s: home_report.Reporter(s, lambda: {})._put(b"{}"),
    "media words": lambda s: words(s).call(),
    "check-in": lambda s: home_client.HomeVoice.check_in(s),
    "asset": lambda s: home_client.HomeVoice._get_asset(s, "/api/robot-lines"),
    "asked-for clip": lambda s: home_client.HomeVoice._post_clip(s, "r1", b"\0\0"),
}


@pytest.mark.parametrize("name", sorted(CALLERS))
def test_plan_c3_each_caller_signs_in_again_once_after_a_401(monkeypatch, name):
    home = Home()
    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: home)
    monkeypatch.setattr(home_pair, "ssl_context", lambda: None)
    session = voice() if name in ("check-in", "asset", "asked-for clip") else Session()
    CALLERS[name](session)
    assert home.cookies == ["session=old", "session=new"]
    assert getattr(session, "sign_ins", getattr(session, "signed", 0)) == 1


def test_plan_c3_the_token_is_private_from_its_first_write(monkeypatch, tmp_path):
    modes = []
    real = os.replace

    def replace(source, target):
        modes.append(stat.S_IMODE(os.stat(source).st_mode))   # the file as it is before anyone can see it under its name
        real(source, target)

    monkeypatch.setattr(os, "replace", replace)
    before = os.umask(0)
    try:
        path = home_pair.save_token("secret-token", tmp_path / "config" / "token")
    finally:
        os.umask(before)
    assert modes == [0o600] and stat.S_IMODE(path.stat().st_mode) == 0o600 and path.read_text() == "secret-token"
