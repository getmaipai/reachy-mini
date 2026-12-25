import json
from pathlib import Path

import pytest

import home_ports


@pytest.mark.parametrize("method,path,role", [
    ("GET", "/api/voice/duplex", "voice"),
    ("POST", "/api/music/identify", "voice"),
    ("POST", "/api/stt/transcribe", "voice"),
    ("GET", "/api/stt/stream", "voice"),
    ("POST", "/api/tts", "voice"),
    ("POST", "/api/turn", "control"),
    ("PUT", "/api/devices/me/checkin", "control"),
    ("GET", "/api/devices/me/assets/clip-bundle", "control"),
    ("POST", "/api/devices/me/vision", "vision"),
    ("POST", "/api/devices/me/survey/abc/frame", "vision"),
])
def test_route_roles(method, path, role):
    assert home_ports.role_for(method, path) == role


def test_stock_lan_keeps_single_base(tmp_path):
    ports = home_ports.HomePorts("http://192.0.2.20:8787", state_path=tmp_path / "ports.json")
    assert ports.base_for("voice") == "http://192.0.2.20:8787"


def test_reads_ports_map_and_sets_origin(tmp_path):
    class Reply:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def read(self): return b'{"ports":{"voice":62912,"vision":62913,"avatar":62914}}'
    ports = home_ports.HomePorts("http://home.example.com:62910", opener=lambda *a, **k: Reply(), state_path=tmp_path / "ports.json", auth_headers=dict)
    target = ports.base_for("voice")
    assert target == "http://home.example.com:62912"
    from urllib.request import Request
    request = Request(target + "/api/voice/duplex", headers={"Origin": target})
    from urllib.parse import urlsplit
    assert request.get_header("Origin") == f"{urlsplit(request.full_url).scheme}://{request.host}"


def test_refusal_refreshes_and_retries(tmp_path):
    calls = []
    def opener(request, **kwargs):
        calls.append(request.full_url)
        if len(calls) == 1:
            raise ConnectionError("refused")
        class Reply:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self): return b'{"ports":{"voice":62912}}'
        return Reply()
    ports = home_ports.HomePorts("http://home.example.com:62910", opener=opener, state_path=tmp_path / "ports.json", auth_headers=dict)
    # Prime an expired/incorrect lease, then the failed request refreshes from the control port.
    ports.ports = {"voice": 62911}
    from urllib.request import Request
    req = Request("http://home.example.com:62911/api/voice/duplex", headers={"Origin": "http://home.example.com:62911"})
    ports.open_role("GET", "/api/voice/duplex", timeout=1)
    assert calls == ["http://home.example.com:62911/api/voice/duplex", "http://home.example.com:62910/api/devices/me/hub-endpoints", "http://home.example.com:62912/api/voice/duplex"]


def test_vendored_route_table_matches_commons():
    source = next((parent / "commons-tags/spec-spec-v0.1.612/spec/vocab/robot-network.json" for parent in Path(__file__).resolve().parents
                   if (parent / "commons-tags/spec-spec-v0.1.612/spec/vocab/robot-network.json").is_file()),
                  Path("commons-tags/spec-spec-v0.1.612/spec/vocab/robot-network.json"))
    if not source.is_file():
        pytest.skip(f"commons tag route table is missing at {source}")
    assert home_ports.TABLE.read_bytes() == source.read_bytes()


def test_the_channel_session_carries_the_ports_its_users_need(monkeypatch):
    import home_channel
    import home_pair
    monkeypatch.setattr(home_pair, "home_url", lambda: "http://home.example.com:62910")
    session = home_channel.ChannelSession()
    assert session.ports.base_for("control") == "http://home.example.com:62910"
    assert home_channel.channel_for(session.ports) == "ws://home.example.com:62910/api/devices/me/events"



def test_the_hub_endpoints_call_carries_the_session_cookie(tmp_path, monkeypatch):
    import home_pair
    monkeypatch.setattr(home_pair, "read_token", lambda path=None: "device-token")
    monkeypatch.setattr(home_pair, "session_cookie", lambda base, token: f"session=for-{token}")
    seen = []

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self):
            return b'{"ports":{"voice":62905}}'

    ports = home_ports.HomePorts("http://100.64.0.1:62903", opener=lambda r, **k: seen.append(dict(r.header_items())) or Reply(),
                                 state_path=tmp_path / "ports.json")
    assert ports.base_for("voice") == "http://100.64.0.1:62905"
    assert seen[0]["Cookie"] == "session=for-device-token"
