"""The robot's recorded lines come from MaiPai Home, in the companion's voice: fetched, checked, swapped in whole, played locally."""
import hashlib
import io
import json
import os
import types
import urllib.error


import clip_rules
import home_clips

HERE = os.path.dirname(os.path.abspath(__file__))
BUNDLED = os.path.join(os.path.dirname(HERE), "clips")
BUNDLE = "/api/devices/me/assets/clip-bundle"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class FakeHome:
    """Home's side: a clip bundle recorded in one voice, served the way /api/devices/me/assets does."""

    def __init__(self, voice="alba", drop=(), extra=True):
        self.calls, self.files, self.fail_after = [], {}, None
        with open(os.path.join(BUNDLED, "manifest.json")) as f:
            ids = [c["id"] for c in json.load(f)["clips"]]
        clips = []
        names = [home_clips.home_id(i) for i in ids if i not in drop] + (["unreachable-1"] if extra else [])
        for name in sorted(names):
            data = b"RIFF" + f"{voice}:{name}".encode() * 8
            self.files[f"/api/devices/me/assets/clip:{name}"] = data
            clips.append({"id": name, "text": f"line {name}", "voice_id": voice, "sha256": sha(data), "bytes": len(data),
                          "file": f"{name}.wav"})
        self.bundle = {"device_id": "d1", "bundle_sha256": sha("".join(c["sha256"] for c in clips).encode()), "clips": clips}

    def get(self, path):
        self.calls.append(path)
        if self.fail_after is not None and len(self.calls) > self.fail_after:
            raise OSError("connection reset")
        if path == BUNDLE:
            if self.bundle is None:
                raise urllib.error.HTTPError(path, 404, "no bundle", {}, io.BytesIO(b""))
            return json.dumps(self.bundle).encode()
        if path not in self.files:
            raise urllib.error.HTTPError(path, 404, "unknown", {}, io.BytesIO(b""))
        return self.files[path]


def installed(home_dir):
    return {name: open(os.path.join(home_dir, name), "rb").read() for name in sorted(os.listdir(home_dir)) if name.endswith(".wav")}


def test_home_ids_are_the_robot_ids_with_dashes():
    assert home_clips.home_id("line.cant_see.1") == "line-cant-see-1"
    assert home_clips.home_id("brain.lost") == "brain-lost" and home_clips.home_id("hello") == "hello"


def test_the_first_sync_installs_every_bundled_line_in_homes_voice(tmp_path):
    home, dest = FakeHome(), str(tmp_path / "home-clips")
    assert home_clips.sync(home.get, BUNDLED, dest) == "updated"
    bundled, mine = clip_rules.load_pack(BUNDLED), clip_rules.load_pack(dest)
    assert set(mine) == set(bundled)                     # same ids, so every rule that names a clip still finds it
    for clip_id, path in mine.items():
        assert os.path.basename(path) == os.path.basename(bundled[clip_id])      # same file names: "line_help" keeps its safety priority
        assert open(path, "rb").read() == home.files[f"/api/devices/me/assets/clip:{home_clips.home_id(clip_id)}"]
    assert "unreachable-1.wav" not in os.listdir(dest)   # lines this robot never says are not fetched
    assert home_clips.installed_sha(dest) == home.bundle["bundle_sha256"]
    assert not os.path.exists(dest + ".new") and not os.path.exists(dest + ".old")


def test_an_unchanged_set_costs_one_small_request(tmp_path):
    home, dest = FakeHome(), str(tmp_path / "home-clips")
    home_clips.sync(home.get, BUNDLED, dest)
    home.calls.clear()
    assert home_clips.sync(home.get, BUNDLED, dest) == "same"
    assert home.calls == [BUNDLE]


def test_a_new_voice_replaces_the_whole_set(tmp_path):
    dest = str(tmp_path / "home-clips")
    home_clips.sync(FakeHome("alba").get, BUNDLED, dest)
    newer = FakeHome("vera")
    assert home_clips.sync(newer.get, BUNDLED, dest) == "updated"
    assert all(data.startswith(b"RIFFvera:") for data in installed(dest).values())
    assert home_clips.installed_sha(dest) == newer.bundle["bundle_sha256"]


def test_a_line_that_fails_its_checksum_leaves_the_old_set_in_place(tmp_path):
    dest = str(tmp_path / "home-clips")
    home_clips.sync(FakeHome("alba").get, BUNDLED, dest)
    before = installed(dest)
    bad = FakeHome("vera")
    bad.files["/api/devices/me/assets/clip:line-help-2"] = b"RIFF" + b"x" * 40
    assert home_clips.sync(bad.get, BUNDLED, dest).startswith("failed")
    assert installed(dest) == before and not os.path.exists(dest + ".new")


def test_a_download_that_stops_part_way_leaves_the_old_set_in_place(tmp_path):
    dest = str(tmp_path / "home-clips")
    home_clips.sync(FakeHome("alba").get, BUNDLED, dest)
    before = installed(dest)
    flaky = FakeHome("vera")
    flaky.fail_after = 6
    assert home_clips.sync(flaky.get, BUNDLED, dest).startswith("failed")
    assert installed(dest) == before and not os.path.exists(dest + ".new")


def test_a_set_missing_one_of_the_robots_lines_is_not_installed(tmp_path):
    dest = str(tmp_path / "home-clips")
    assert home_clips.sync(FakeHome(drop=("line.help.1",)).get, BUNDLED, dest).startswith("incomplete")
    assert not os.path.exists(dest) and not os.path.exists(dest + ".new")


def test_a_manifest_that_does_not_match_its_own_checksum_is_refused(tmp_path):
    home, dest = FakeHome(), str(tmp_path / "home-clips")
    home.bundle["bundle_sha256"] = "0" * 64
    assert home_clips.sync(home.get, BUNDLED, dest).startswith("failed")
    assert not os.path.exists(dest)


def test_home_with_no_set_yet_or_not_answering_changes_nothing_and_never_raises(tmp_path):
    dest = str(tmp_path / "home-clips")
    empty = FakeHome()
    empty.bundle = None
    assert home_clips.sync(empty.get, BUNDLED, dest) == "none"

    def down(path):
        raise OSError("no route to host")

    assert home_clips.sync(down, BUNDLED, dest).startswith("failed")
    assert home_clips.sync(lambda path: b"not json", BUNDLED, dest).startswith("failed")
    assert not os.path.exists(dest)


def test_a_bundled_line_resolves_to_homes_copy_once_a_set_is_installed(tmp_path):
    dest = str(tmp_path / "home-clips")
    bundled = os.path.join(BUNDLED, "line_help_1.wav")
    assert home_clips.resolve(bundled, BUNDLED, dest) == bundled           # never synced: the bundled clip
    home_clips.sync(FakeHome().get, BUNDLED, dest)
    assert home_clips.resolve(bundled, BUNDLED, dest) == os.path.join(dest, "line_help_1.wav")
    assert home_clips.resolve("/kit/sounds/chime.wav", BUNDLED, dest) == "/kit/sounds/chime.wav"
    os.remove(os.path.join(dest, "line_help_1.wav"))
    assert home_clips.resolve(bundled, BUNDLED, dest) == bundled           # a missing file falls back, a line is never lost


def test_the_kit_plays_homes_copy_of_a_line(tmp_path, monkeypatch):
    import agent_service
    kit = tmp_path / "kit"
    (kit / "clips").mkdir(parents=True)
    for name in os.listdir(BUNDLED):
        (kit / "clips" / name).write_bytes(open(os.path.join(BUNDLED, name), "rb").read())
    home_clips.sync(FakeHome().get, str(kit / "clips"), str(kit / "home-clips"))
    posted = []
    monkeypatch.setattr(agent_service, "KIT", str(kit))
    monkeypatch.setattr(agent_service, "post", lambda path, body=None, timeout=30: posted.append(body))
    monkeypatch.setattr(agent_service.sound_out, "play", lambda path, log, seconds: posted.append(path))
    monkeypatch.setattr(agent_service.speaker.DEFAULT, "play", lambda prio, name, go, ttl=0: (posted.append(prio), go(), True)[2])
    agent_service.play(str(kit / "clips" / "line_help_1.wav"))
    assert posted == [agent_service.speaker.SAFETY, str(kit / "home-clips" / "line_help_1.wav")]


def test_home_mode_syncs_the_set_with_the_signed_in_session(monkeypatch):
    import home_client
    seen = []
    voice = home_client.HomeVoice()
    voice.base, voice.cookie = "http://192.0.2.20:8787", "session=abc"
    import home_ports
    voice.ports = home_ports.HomePorts(voice.base)    # the address is set after construction here, so the role lookup needs its table

    class Reply:
        status = 200

        def read(self):
            return b"bytes"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def opener(request, timeout=None, context=None):
        seen.append((request.full_url, request.get_header("Cookie"), request.get_header("Origin")))
        return Reply()

    monkeypatch.setattr(home_client.urllib.request, "build_opener", lambda *handlers: types.SimpleNamespace(open=opener))
    monkeypatch.setattr(home_clips, "sync", lambda get, bundled, dest: seen.append((get(BUNDLE), os.path.basename(bundled), os.path.basename(dest))) or "updated")
    assert voice.sync_clips() == "updated"
    assert seen == [("http://192.0.2.20:8787" + BUNDLE, "session=abc", "http://192.0.2.20:8787"), (b"bytes", "clips", "home-clips")]

    def boom(get, bundled, dest):
        raise RuntimeError("anything")

    monkeypatch.setattr(home_clips, "sync", boom)
    assert voice.sync_clips().startswith("failed")           # a sync problem never reaches the heartbeat


def test_the_heartbeat_syncs_after_each_check_in():
    import inspect
    import home_client
    source = inspect.getsource(home_client.heartbeat)
    assert source.index("voice.check_in") < source.index("voice.sync_clips")


def test_the_new_file_is_installed_and_checked_for_drift():
    root = os.path.dirname(os.path.dirname(HERE))
    assert os.path.isfile(os.path.join(root, "agent", "home_clips.py"))   # every file under agent/ ships (test_plan_f10_installer)
    assert "home_clips.py" in open(os.path.join(root, "scripts/robot-drift.sh")).read()
