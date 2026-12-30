"""The camera focus, exposure and white balance patch: the kit edits Pollen's media server once, keeps a backup, and restarts the daemon only when the file changed."""
import os
import pathlib
import subprocess

AGENT_DIR = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = AGENT_DIR / "camera-color.sh"

FAKE = '''import gi
gi.require_version("Gst", "1.0")


class MediaServer:
    def _build_libcamera_source(self):
        camerasrc = Gst.ElementFactory.make("libcamerasrc")
        capsfilter = Gst.Caps.from_string("video/x-raw")
        return [camerasrc, capsfilter]
'''


def setup(tmp_path, text=FAKE, env=None):
    site = tmp_path / "site-packages"
    target = site / "reachy_mini" / "media" / "media_server.py"
    target.parent.mkdir(parents=True)
    target.write_text(text)
    home = tmp_path / "home"
    (home / "maipai-agent").mkdir(parents=True)
    base = {"HOME": str(home), "AGENT_MEDIA_SERVER": str(target)}
    base.update(env or {})
    return target, base


def run(base, *args):
    return subprocess.run(["bash", str(SCRIPT), *args], capture_output=True, text=True, env={**os.environ, **base})


def test_apply_inserts_the_daylight_block_at_the_anchor_indent(tmp_path):
    target, base = setup(tmp_path)
    result = run(base, "apply")
    assert result.returncode == 0, result.stderr
    lines = target.read_text().splitlines()
    anchor = next(i for i, line in enumerate(lines) if "libcamerasrc" in line and "make" in line)
    assert lines[anchor + 1].startswith("        # maipai-agent camera color")
    body = target.read_text()
    assert 'camerasrc.set_property("af-mode", 2)' in body
    assert 'camerasrc.set_property("ae-exposure-mode", 1)' in body
    assert 'camerasrc.set_property("awb-mode", 5)' in body
    assert (tmp_path / "site-packages" / "reachy_mini" / "media" / "media_server.py.maipai-orig").is_file()


def test_apply_is_idempotent_and_keeps_one_backup(tmp_path):
    target, base = setup(tmp_path)
    assert run(base, "apply").returncode == 0
    first = target.read_text()
    backup = backup_of(target).read_text()
    again = run(base, "apply")
    assert again.returncode == 0, again.stderr
    assert target.read_text() == first
    assert backup_of(target).read_text() == backup


def test_auto_keeps_focus_and_exposure_but_drops_the_awb_line(tmp_path):
    target, base = setup(tmp_path)
    assert run(base, "apply").returncode == 0
    assert "awb-mode" in target.read_text()
    auto = run({**base, "AGENT_CAMERA_AWB": "auto"}, "apply")
    assert auto.returncode == 0, auto.stderr
    body = target.read_text()
    assert "awb-mode" not in body
    assert 'camerasrc.set_property("af-mode", 2)' in body
    assert 'camerasrc.set_property("ae-exposure-mode", 1)' in body
    compile_check = subprocess.run(["python3", "-c", "import py_compile, sys; py_compile.compile(sys.argv[1], cfile=sys.argv[2], doraise=True)",
                                    str(target), str(tmp_path / "check.pyc")], capture_output=True, text=True)
    assert compile_check.returncode == 0, compile_check.stderr


def test_kit_env_can_select_auto(tmp_path):
    target, base = setup(tmp_path)
    assert run(base, "apply").returncode == 0
    env_file = pathlib.Path(base["HOME"]) / "maipai-agent" / "agent.env"
    env_file.write_text("AGENT_CAMERA_AWB=auto\n")
    assert run(base, "apply").returncode == 0
    assert "awb-mode" not in target.read_text()


def test_apply_upgrades_an_older_marked_block(tmp_path):
    older = FAKE.replace('        capsfilter = Gst.Caps.from_string("video/x-raw")',
                         '        # maipai-agent camera color\n'
                         '        try:\n'
                         '            camerasrc.set_property("awb-mode", 5)\n'
                         '        except Exception:\n'
                         '            pass\n'
                         '        capsfilter = Gst.Caps.from_string("video/x-raw")')
    target, base = setup(tmp_path, text=older)
    result = run(base, "apply")
    assert result.returncode == 0, result.stderr
    body = target.read_text()
    assert body.count("# maipai-agent camera color") == 1
    assert 'camerasrc.set_property("af-mode", 2)' in body
    assert 'camerasrc.set_property("ae-exposure-mode", 1)' in body
    assert 'camerasrc.set_property("awb-mode", 5)' in body
    again = run(base, "apply")
    assert again.returncode == 0, again.stderr
    assert "nothing changed" in again.stdout


def test_a_missing_file_says_what_to_do_and_changes_nothing(tmp_path):
    target, base = setup(tmp_path)
    missing = tmp_path / "nope" / "media_server.py"
    result = run({**base, "AGENT_MEDIA_SERVER": str(missing)}, "apply")
    assert result.returncode == 1
    assert str(missing) in result.stderr and "AGENT_MEDIA_SERVER" in result.stderr


def test_a_file_without_the_anchor_line_fails_loudly(tmp_path):
    target, base = setup(tmp_path, text="x = 1\nprint(x)\n")
    result = run(base, "apply")
    assert result.returncode == 1
    assert "libcamerasrc" in result.stderr
    assert target.read_text() == "x = 1\nprint(x)\n"


def test_the_daemon_is_restarted_only_when_the_file_changed(tmp_path):
    import fake_daemon

    server, url = fake_daemon.start()
    try:
        target, base = setup(tmp_path, env={"AGENT_DAEMON_RESTART_URL": url + "/api/daemon/restart"})
        assert run(base, "apply").returncode == 0
        assert server.posted == ["/api/daemon/restart"]
        assert run(base, "apply").returncode == 0
        assert server.posted == ["/api/daemon/restart"]
        assert run({**base, "AGENT_CAMERA_AWB": "auto"}, "apply").returncode == 0
        assert server.posted == ["/api/daemon/restart", "/api/daemon/restart"]
        assert run({**base, "AGENT_CAMERA_AWB": "auto", "AGENT_DAEMON_RESTART_URL": ""}, "apply").returncode == 0
        assert server.posted == ["/api/daemon/restart", "/api/daemon/restart"]
    finally:
        server.shutdown()


def test_an_uncompilable_result_is_put_back_from_the_backup(tmp_path):
    broken = FAKE.replace('capsfilter = Gst.Caps.from_string("video/x-raw")', 'capsfilter = Gst.Caps.from_string(')
    target, base = setup(tmp_path, text=broken)
    result = run(base, "apply")
    assert result.returncode == 1
    assert "does not compile" in result.stderr
    assert pathlib.Path(str(target) + ".maipai-orig").read_text() == broken

GAPPED = FAKE.replace('        capsfilter =', '\n        # Pollen comment after the source\n        capsfilter =')


def backup_of(target):
    return pathlib.Path(str(target) + ".maipai-orig")


def test_apply_keeps_pollens_lines_that_follow_the_block(tmp_path):
    target, base = setup(tmp_path, text=GAPPED)
    assert run(base, "apply").returncode == 0
    assert run({**base, "AGENT_CAMERA_AWB": "auto"}, "apply").returncode == 0
    assert "\n\n        # Pollen comment after the source\n        capsfilter =" in target.read_text()
    again = run({**base, "AGENT_CAMERA_AWB": "auto"}, "apply")
    assert "nothing changed" in again.stdout


def test_apply_refreshes_the_backup_when_pollen_shipped_a_new_file(tmp_path):
    target, base = setup(tmp_path)
    assert run(base, "apply").returncode == 0
    updated = FAKE.replace("video/x-raw", "video/x-bayer")
    target.write_text(updated)
    assert run(base, "apply").returncode == 0
    assert backup_of(target).read_text() == updated


def test_undo_restores_the_original_bytes_and_restarts_once(tmp_path):
    import fake_daemon

    server, url = fake_daemon.start()
    try:
        target, base = setup(tmp_path, text=GAPPED, env={"AGENT_DAEMON_RESTART_URL": url + "/api/daemon/restart"})
        assert run(base, "apply").returncode == 0
        undone = run(base, "undo")
        assert undone.returncode == 0, undone.stderr
        assert target.read_text() == GAPPED
        assert server.posted == ["/api/daemon/restart"] * 2
        again = run(base, "undo")
        assert again.returncode == 0, again.stderr
        assert "nothing to undo" in again.stdout
        assert server.posted == ["/api/daemon/restart"] * 2
    finally:
        server.shutdown()


def test_undo_restores_a_file_an_older_kit_stripped_blank_and_comment_lines_from(tmp_path):
    target, base = setup(tmp_path, text=GAPPED, env={"AGENT_DAEMON_RESTART_URL": ""})
    assert run(base, "apply").returncode == 0
    target.write_text(target.read_text().replace("\n\n        # Pollen comment after the source\n", "\n"))
    undone = run(base, "undo")
    assert undone.returncode == 0, undone.stderr
    assert target.read_text() == GAPPED


def test_undo_leaves_a_file_with_other_edits_alone_and_says_what_to_do(tmp_path):
    target, base = setup(tmp_path, env={"AGENT_DAEMON_RESTART_URL": ""})
    assert run(base, "apply").returncode == 0
    edited = target.read_text() + "\nEXTRA = 1\n"
    target.write_text(edited)
    result = run(base, "undo")
    assert result.returncode == 1
    assert target.read_text() == edited
    assert str(target) + ".maipai-orig" in result.stderr


def test_undo_without_a_backup_says_what_to_do(tmp_path):
    target, base = setup(tmp_path, env={"AGENT_DAEMON_RESTART_URL": ""})
    assert run(base, "apply").returncode == 0
    backup_of(target).unlink()
    patched = target.read_text()
    result = run(base, "undo")
    assert result.returncode == 1
    assert target.read_text() == patched
    assert "Reinstall" in result.stderr


def test_an_unknown_command_is_refused_and_changes_nothing(tmp_path):
    target, base = setup(tmp_path)
    result = run(base, "remove")
    assert result.returncode == 2
    assert target.read_text() == FAKE


def test_plan_ah10_apply_then_undo_with_mark_and_no_backup(tmp_path):
    target, base = setup(tmp_path, env={"AGENT_DAEMON_RESTART_URL": ""})
    marked = FAKE.replace('        capsfilter =', '        # maipai-agent camera color\n        try:\n            camerasrc.set_property("af-mode", 2)\n        except Exception:\n            pass\n        capsfilter =')
    target.write_text(marked)
    backup_of(target).unlink(missing_ok=True)
    assert run(base, "apply").returncode == 0
    assert backup_of(target).read_text() == FAKE          # Pollen's file, never the edited one
    assert 'camerasrc.set_property("af-mode", 2)' in target.read_text()
    undone = run(base, "undo")
    assert undone.returncode == 0, undone.stderr
    assert target.read_text() == FAKE
