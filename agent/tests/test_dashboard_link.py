"""The robot tells Home where its server dashboard is: the file written by scripts/dashboard-run.sh goes into the check-in."""
import os
import pathlib
import subprocess
import types

import pytest

import dashboard_link

REPO = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "dashboard-run.sh"


@pytest.mark.parametrize("url", ["http://192.0.2.10:8650/", "https://dash.example.com/x?a=1", "http://192.0.2.10:8650"])
def test_a_plain_address_is_accepted(url):
    assert dashboard_link.valid(url) == url


@pytest.mark.parametrize("url", ["", None, "javascript:alert(1)", "ftp://192.0.2.10/", "http://user:pw@192.0.2.10/", "http://user@192.0.2.10/",
                                 "http:///x", "http://192.0.2.10:99999/", "http://192.0.2.10/ x", "http://192.0.2.10/" + "a" * 200])
def test_an_address_home_would_refuse_is_dropped(url):
    assert dashboard_link.valid(url) is None


def test_the_file_is_read_and_a_missing_or_bad_file_gives_none(tmp_path):
    path = tmp_path / "dashboard-url"
    assert dashboard_link.read(str(path)) is None
    path.write_text("http://192.0.2.10:8650/\n")
    assert dashboard_link.read(str(path)) == "http://192.0.2.10:8650/"
    path.write_text("http://me:secret@192.0.2.10/\n")
    assert dashboard_link.read(str(path)) is None


def _capture_checkin(monkeypatch, tmp_path, url_file):
    import home_client
    monkeypatch.setenv("AGENT_DASHBOARD_URL_FILE", str(url_file))
    sent = {}

    class Done:
        status = 200

        def read(self):
            return b""

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(request, timeout=0, context=None):
        sent["body"] = __import__("json").loads(request.data)
        return Done()

    monkeypatch.setattr(home_client.urllib.request, "build_opener", lambda *handlers: types.SimpleNamespace(open=fake_urlopen))
    monkeypatch.setattr(home_client, "local_ip", lambda base: None)
    monkeypatch.setattr(home_client, "signal_level", lambda **kw: None)
    client = home_client.HomeVoice.__new__(home_client.HomeVoice)
    client.base, client.cookie, client.session_running = "http://192.0.2.20:8787", "c", False
    client.ports = type("P", (), {"base_for": lambda self, name: "http://192.0.2.20:8787"})()
    client.check_in()
    return sent["body"]


def test_the_check_in_carries_dashboard_url_only_while_the_file_exists(monkeypatch, tmp_path):
    path = tmp_path / "dashboard-url"
    assert "dashboard_url" not in _capture_checkin(monkeypatch, tmp_path, path)
    path.write_text("http://192.0.2.10:8650/\n")
    assert _capture_checkin(monkeypatch, tmp_path, path)["dashboard_url"] == "http://192.0.2.10:8650/"
    path.write_text("")      # dashboard-run.sh stop empties the file: Home is told to clear its link
    assert _capture_checkin(monkeypatch, tmp_path, path)["dashboard_url"] == ""
    path.unlink()
    assert "dashboard_url" not in _capture_checkin(monkeypatch, tmp_path, path)


def _run(tmp_path, *args):
    """Run dashboard-run.sh with a fake ssh that runs the remote command against a scratch home."""
    fake = tmp_path / "fakessh"
    fake.write_text('#!/bin/bash\nwhile [ $# -gt 1 ]; do shift; done\nHOME="%s" bash -c "$1"\n' % (tmp_path / "robot"))
    fake.chmod(0o755)
    (tmp_path / "robot" / "maipai-agent").mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, DASHBOARD_SSH=str(fake), AGENT_SSH_KEY=str(tmp_path / "nokey"))
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=30)


def test_the_script_writes_and_clears_the_robot_file(tmp_path):
    target = tmp_path / "robot" / "maipai-agent" / "dashboard-url"
    result = _run(tmp_path, "link-set", "http://192.0.2.10:8650/")
    assert result.returncode == 0, result.stdout + result.stderr
    assert target.read_text().strip() == "http://192.0.2.10:8650/"
    assert dashboard_link.read(str(target)) == "http://192.0.2.10:8650/"
    result = _run(tmp_path, "link-clear")
    assert result.returncode == 0 and target.read_text() == "" and dashboard_link.read(str(target)) == ""
    result = _run(tmp_path, "link-clear")      # stopping twice, or with no file, creates nothing new
    target.unlink()
    assert _run(tmp_path, "link-clear").returncode == 0 and not target.exists()


@pytest.mark.parametrize("url", ["http://u:p@192.0.2.10/", "ftp://192.0.2.10/", "http://192.0.2.10/;rm -rf x", "http://192.0.2.10/'", "http://192.0.2.10/" + "a" * 200, ""])
def test_the_script_refuses_an_address_home_would_refuse(tmp_path, url):
    result = _run(tmp_path, "link-set", url)
    assert result.returncode != 0
    assert not (tmp_path / "robot" / "maipai-agent" / "dashboard-url").exists()
