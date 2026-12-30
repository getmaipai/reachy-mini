"""agent-deploy.sh against a scratch home: stamp, hashes, kept copy, hooks, rollback. No robot."""
import os
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
HOOK = """#!/bin/bash
echo "$1" >> "$KIT/hook.log"
[ "$1" = apply ] && echo applied > "$KIT/hook.state"
[ "$1" = undo ] && rm -f "$KIT/hook.state"
exit 0
"""


def make_src(tmp, marker="one", hook=False):
    src = tmp / ("src-%s-%s" % (marker, "hook" if hook else "plain"))
    if src.exists():
        shutil.rmtree(src)
    shutil.copytree(ROOT / "agent", src, ignore=shutil.ignore_patterns("tests", "__pycache__", "system"))
    (src / "agent.env.example").write_text("# marker " + marker + "\n")
    if hook:
        (src / "system").mkdir(exist_ok=True)
        (src / "system" / "10-demo.sh").write_text(HOOK)
    return src


def deploy(home, src, *args, **extra_env):
    # fake crontab and pkill, so a test never touches this computer's own jobs or programs
    fakebin = home.parent / "fakebin"
    fakebin.mkdir(exist_ok=True)
    for name in ("crontab", "pkill"):
        (fakebin / name).write_text("#!/bin/bash\nexit 0\n")
        (fakebin / name).chmod(0o755)
    extra_path = extra_env.pop("PATH", os.environ["PATH"])
    env = dict(os.environ, AGENT_SRC=str(src), PATH=f"{fakebin}:{extra_path}", **extra_env)
    return subprocess.run(["bash", str(ROOT / "scripts/agent-deploy.sh"), "--local", str(home), *args],
                          capture_output=True, text=True, cwd=ROOT, env=env)


def test_deploy_stamps_and_verifies(tmp_path):
    home = tmp_path / "home"; home.mkdir()
    r = deploy(home, make_src(tmp_path))
    assert r.returncode == 0, r.stderr
    kit = home / "maipai-agent"
    assert "commit=" in (kit / "DEPLOYED").read_text()
    assert not (kit / ".stage").exists()
    v = deploy(home, make_src(tmp_path), "--verify")
    assert v.returncode == 0 and "hashes=ok" in v.stdout
    (kit / "agent_service.py").write_text("tampered\n")
    assert deploy(home, make_src(tmp_path), "--verify").returncode != 0


def test_rollback_restores_previous_files_and_stamp(tmp_path):
    home = tmp_path / "home"; home.mkdir()
    assert deploy(home, make_src(tmp_path, "one")).returncode == 0
    first = (home / "maipai-agent" / "DEPLOYED").read_text()
    assert deploy(home, make_src(tmp_path, "two")).returncode == 0
    assert "marker two" in (home / "maipai-agent" / "agent.env.example").read_text()
    r = deploy(home, make_src(tmp_path, "two"), "--rollback")
    assert r.returncode == 0, r.stderr
    assert "marker one" in (home / "maipai-agent" / "agent.env.example").read_text()
    assert (home / "maipai-agent" / "DEPLOYED").read_text() == first
    assert deploy(home, make_src(tmp_path), "--rollback").returncode != 0   # nothing left to undo


def test_hooks_run_in_order_and_rollback_undoes_them(tmp_path):
    home = tmp_path / "home"; home.mkdir()
    assert deploy(home, make_src(tmp_path, "one")).returncode == 0
    assert deploy(home, make_src(tmp_path, "two", hook=True)).returncode == 0
    kit = home / "maipai-agent"
    assert (kit / "hook.log").read_text().split() == ["pre-deploy", "apply", "post-deploy"]
    assert (kit / "hook.state").exists()
    assert deploy(home, make_src(tmp_path), "--undo", "10-demo").returncode == 0
    assert not (kit / "hook.state").exists()
    assert deploy(home, make_src(tmp_path, "two", hook=True), "--undo", "99-none").returncode != 0
    assert deploy(home, make_src(tmp_path), "--rollback").returncode == 0
    assert not (kit / "system" / "10-demo.sh").exists()


def test_failing_apply_hook_rolls_back(tmp_path):
    home = tmp_path / "home"; home.mkdir()
    assert deploy(home, make_src(tmp_path, "one")).returncode == 0
    src = make_src(tmp_path, "two", hook=True)
    (src / "system" / "10-demo.sh").write_text('#!/bin/bash\n[ "$1" = apply ] && exit 1\nexit 0\n')
    r = deploy(home, src)
    assert r.returncode != 0
    assert "marker one" in (home / "maipai-agent" / "agent.env.example").read_text()


def test_failed_copy_rolls_back_and_does_not_write_a_new_stamp(tmp_path):
    home = tmp_path / "home"; home.mkdir()
    assert deploy(home, make_src(tmp_path, "one")).returncode == 0
    kit = home / "maipai-agent"
    old_stamp = (kit / "DEPLOYED").read_text()
    src = make_src(tmp_path, "two")
    # Force the robot-side copy to fail for this destination while allowing setup and rollback.
    fakebin = home.parent / "copybin"; fakebin.mkdir()
    cp = fakebin / "cp"
    cp.write_text('#!/bin/bash\ncase "$*" in *agent_service.py.new*) exit 1 ;; esac\nexec /bin/cp "$@"\n')
    cp.chmod(0o755)
    r = deploy(home, src, PATH=f"{fakebin}:{os.environ['PATH']}")
    assert r.returncode != 0
    assert "marker one" in (kit / "agent.env.example").read_text()
    assert (kit / "DEPLOYED").read_text() == old_stamp


def test_rollback_only_undoes_numbered_hooks_not_other_files_in_system(tmp_path):
    home = tmp_path / "home"; home.mkdir()
    assert deploy(home, make_src(tmp_path, "one")).returncode == 0
    src = make_src(tmp_path, "two", hook=True)
    (src / "system" / "helper-file").write_text("not a hook\n")
    (src / "system" / "maipai-input.nft").write_text("rules\n")
    assert deploy(home, src).returncode == 0
    r = deploy(home, make_src(tmp_path, "two", hook=True), "--rollback")
    assert r.returncode == 0 and "undo of system/helper-file failed" not in r.stdout + r.stderr
    assert not (home / "maipai-agent" / "system" / "helper-file").exists()


def test_deploy_moves_an_old_install_first(tmp_path):
    home = tmp_path / "home"
    old = home / "maipai-kit"
    old.mkdir(parents=True)
    (old / "kit.env").write_text("KIT_VOLUME=70\n")
    result = deploy(home, make_src(tmp_path, "one"))
    assert result.returncode == 0, result.stdout + result.stderr
    assert old.is_symlink()
    assert "AGENT_VOLUME=70" in (home / "maipai-agent/agent.env").read_text()


def test_deploy_installs_the_shared_package_into_the_daemon_only_when_missing_or_old(tmp_path, monkeypatch):
    home = tmp_path / "home"; home.mkdir()
    log, have = tmp_path / "pip.log", tmp_path / "have"
    py = tmp_path / "daemon-python"
    py.write_text(f'#!/bin/bash\nif [ "$3" = freeze ]; then cat {have} 2>/dev/null; else echo "$*" >> {log}; echo "${{@: -1}}" > {have}; fi\n')
    py.chmod(0o755)
    monkeypatch.setenv("AGENT_DAEMON_PYTHON", str(py))
    have.write_text("maipai-bot-host @ https://example.com/old.tar.gz\n")
    for _ in range(2):
        result = deploy(home, make_src(tmp_path))
        assert result.returncode == 0, result.stdout + result.stderr
    pin = (ROOT / "agent/install.sh").read_text().split('BOT_HOST_COMMIT="')[1][:40]
    assert len(log.read_text().splitlines()) == 1 and pin in log.read_text()


def test_deploy_installs_the_shared_package_into_the_agent_venv_too(tmp_path, monkeypatch):
    home = tmp_path / "home"; home.mkdir()
    log = tmp_path / "pip.log"
    for name, var in (("daemon-python", "AGENT_DAEMON_PYTHON"), ("kit-python", "AGENT_KIT_PYTHON")):
        py = tmp_path / name
        py.write_text(f'#!/bin/bash\nif [ "$3" = freeze ]; then :; else echo "{name} $*" >> {log}; fi\n')
        py.chmod(0o755)
        monkeypatch.setenv(var, str(py))
    result = deploy(home, make_src(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr
    lines = log.read_text().splitlines()
    assert [l.split()[0] for l in lines] == ["daemon-python", "kit-python"]


def test_deploy_with_an_older_helper_installed_and_no_root_waits_for_the_owner(tmp_path):
    """The robot after helper v3: the helper answers, `sudo -n install` is refused. The deploy must finish and name the one waiting step, not roll back."""
    home = tmp_path / "home"; home.mkdir()
    src = make_src(tmp_path, "one")
    (src / "system").mkdir(exist_ok=True)
    for name in ("90-root-helper.sh", "lib-root.sh", "maipai-system"):
        shutil.copy(ROOT / "agent" / "system" / name, src / "system" / name)
    installed = tmp_path / "installed-helper"
    installed.write_text("#!/bin/bash\nVERSION=3\n")
    sudo = tmp_path / "sudobin"; sudo.mkdir()
    (sudo / "sudo").write_text('#!/bin/bash\ncase "$3" in version) echo 3; exit 0 ;; esac\ncase "$2" in install|visudo) echo "sudo: a password is required" >&2; exit 1 ;; esac\nexit 0\n')
    (sudo / "sudo").chmod(0o755)
    r = deploy(home, src, MAIPAI_HELPER_PATH=str(installed), PATH=f"{sudo}:{os.environ['PATH']}")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "waiting for the owner" in r.stdout + r.stderr
    assert "rolling back" not in r.stdout + r.stderr
    assert "commit=" in (home / "maipai-agent" / "DEPLOYED").read_text()


# --- the wait for the kit to start after a restart (2026-12-25: run.sh restarted the daemon, which took 32 s; the old 15 s wait rolled the deploy back) ---

def _restart_kit(tmp_path, run_sh, wait=None):
    """Run deploy-remote.sh's restart_kit alone against a fake run.sh. Returns (rc, stderr, seconds)."""
    import time
    kit = tmp_path / "home" / "maipai-agent"
    kit.mkdir(parents=True)
    (kit / "run.sh").write_text(run_sh)
    (kit / "run.sh").chmod(0o755)
    fake = tmp_path / "fakebin"
    fake.mkdir()
    for name in ("pkill", "flock"):
        (fake / name).write_text("#!/bin/bash\nexit 0\n")
        (fake / name).chmod(0o755)
    (fake / "setsid").write_text('#!/bin/bash\nexec "$@"\n')       # the robot has setsid; a Mac does not
    (fake / "setsid").chmod(0o755)
    # The deploy looks for the kit by process name, and on the robot there is one kit. On this Mac other test runs have theirs:
    # look only for this test's own.
    (fake / "pgrep").write_text(f'#!/bin/bash\nargs=("$@")\nfor i in "${{!args[@]}}"; do args[$i]="${{args[$i]//maipai-agent\\//{kit}/}}"; done\n'
                                'exec /usr/bin/pgrep "${args[@]}"\n')
    (fake / "pgrep").chmod(0o755)
    text = (ROOT / "agent/deploy-remote.sh").read_text()
    func = text[text.index("restart_kit() {"):text.index("check_manifest() {")]
    driver = f'KIT="{kit}"\n{func}\nrestart_kit\n'
    env = dict(os.environ, PATH=f"{fake}:{os.environ['PATH']}")
    if wait:
        env["AGENT_START_WAIT"] = str(wait)
    t = time.time()
    r = subprocess.run(["bash", "-c", driver], capture_output=True, text=True, env=env, timeout=150)
    subprocess.run(["pkill", "-f", f"{kit}/"], capture_output=True)     # the kit and a run.sh still waiting: nothing is left behind
    return r.returncode, r.stderr, time.time() - t


def _slow_run_sh(seconds):
    # exec -a gives the process the name the deploy looks for, as the real run.sh does by exec'ing the kit's python
    return f'#!/bin/bash\nsleep {seconds}\nexec -a "$(dirname "$0")/agent_service.py" sleep 60\n'


def test_a_daemon_restart_inside_run_sh_does_not_fail_the_deploy(tmp_path):
    rc, err, took = _restart_kit(tmp_path, _slow_run_sh(18))        # longer than the old 15 s wait; the real one took about 40 s
    assert rc == 0, err
    assert took >= 18


def test_a_run_sh_that_exits_without_a_kit_fails_at_once_and_says_so(tmp_path):
    rc, err, took = _restart_kit(tmp_path, "#!/bin/bash\necho no python\nexit 3\n")
    assert rc != 0 and took < 10
    assert "exited without starting it" in err and "no python" in err


def test_a_run_sh_that_never_starts_the_kit_fails_after_the_bound_and_names_what_it_waited_for(tmp_path):
    rc, err, took = _restart_kit(tmp_path, "#!/bin/bash\nsleep 120\n", wait=3)
    assert rc != 0 and 2 <= took < 90           # bounded well short of the 120 s run.sh, with room for a busy machine
    assert "within 3 s" in err and "restarts the daemon" in err


def _robot_home(tmp_path, name, env_text):
    """A scratch home with the kit installed: agent.env as given, plus the fake commands check.sh calls."""
    home = tmp_path / ("home-" + name)
    kit = home / "maipai-agent"
    kit.mkdir(parents=True)
    shutil.copy(ROOT / "agent" / "check.sh", kit / "check.sh")
    shutil.copy(ROOT / "agent" / "default-volume.sh", kit / "default-volume.sh")
    (kit / "agent.env").write_text(env_text)
    (home / ".asoundrc").write_text("pcm.reachymini_audio_src { type hw }\nchannels 2\n")
    fakebin = tmp_path / ("fakebin-" + name)
    fakebin.mkdir()
    for name in ("curl", "pgrep", "lsusb"):
        (fakebin / name).write_text('#!/bin/bash\nexit 0\n')
        (fakebin / name).chmod(0o755)
    return home, kit, fakebin


def _run_check_sh(home, kit, fakebin, volume):
    """Run the real check.sh against a daemon that reports `volume`. Returns its volume verdict lines."""
    (fakebin / "curl").write_text(
        '#!/bin/bash\nurl=""\nfor a in "$@"; do case "$a" in http*) url="$a" ;; esac; done\n'
        'case "$url" in\n'
        '  */api/state/full) echo \'{"head_pose": {"pitch": 0.0, "z": 0.0}}\' ;;\n'
        '  */api/apps/current-app-status) echo \'{"state": "idle"}\' ;;\n'
        '  */api/volume/current) echo \'{"volume": %s}\' ;;\n'
        'esac\n' % volume)
    (fakebin / "pgrep").write_text('#!/bin/bash\nexit 0\n')
    (fakebin / "lsusb").write_text('#!/bin/bash\necho "Bus 001 Device 002: ID 2e8a:10fc"\n')
    r = subprocess.run(["bash", str(kit / "check.sh")], capture_output=True, text=True,
                       env=dict(os.environ, HOME=str(home), PATH=f"{fakebin}:{os.environ['PATH']}"))
    return [line for line in r.stdout.splitlines() if line.startswith(("PASS volume", "FAIL volume"))]


def test_plan_ah3_check_sh_volume_default_and_quotes(tmp_path):
    home, kit, fakebin = _robot_home(tmp_path, "unset", "AGENT_BRAIN_MODE=agent\n")
    assert _run_check_sh(home, kit, fakebin, 100) == ["PASS volume: speaker is at 100 (AGENT_VOLUME)"]
    assert _run_check_sh(home, kit, fakebin, 62) == [
        "FAIL volume: speaker is at 62, expected 100; run ~/maipai-agent/default-volume.sh or set AGENT_VOLUME in agent.env"]

    home, kit, fakebin = _robot_home(tmp_path, "quoted", 'AGENT_BRAIN_MODE=agent\nAGENT_VOLUME="70"\n')
    assert _run_check_sh(home, kit, fakebin, 70) == ["PASS volume: speaker is at 70 (AGENT_VOLUME)"]

    # default-volume.sh sends the same level the check expects when agent.env says nothing.
    home, kit, fakebin = _robot_home(tmp_path, "post", "AGENT_BRAIN_MODE=agent\n")
    (fakebin / "curl").write_text(
        '#!/bin/bash\nurl=""; body=""\nfor a in "$@"; do case "$a" in http*) url="$a" ;; *) body="$a" ;; esac; done\n'
        'case "$url" in */api/volume/set) echo "$body" ;; *) echo \'{"volume": 100}\' ;; esac\n')
    r = subprocess.run(["bash", str(kit / "default-volume.sh")], capture_output=True, text=True,
                       env=dict(os.environ, HOME=str(home), PATH=f"{fakebin}:{os.environ['PATH']}"))
    assert '{"volume": 100}' in r.stdout, r.stdout + r.stderr
