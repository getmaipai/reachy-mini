"""Stock mode runs every system hook's undo. An undo must be safe when its thing was never installed: it says so and exits 0,
and it never calls sudo (the robot that ran stock on 2026-12-25 showed "No such file", a usage error and a refusal)."""
import os
import pathlib
import stat
import subprocess

SYSTEM = pathlib.Path(__file__).resolve().parents[1] / "system"
MODE = pathlib.Path(__file__).resolve().parents[1] / "brain-mode.sh"


def hook(tmp_path, name, **extra):
    b = tmp_path / "bin"
    b.mkdir(exist_ok=True)
    log = tmp_path / "sudo.log"
    sudo = b / "sudo"
    sudo.write_text(f'#!/bin/bash\necho "$*" >> {log}\necho "sudo: no such file or usage error" >&2\nexit 1\n')
    sudo.chmod(sudo.stat().st_mode | stat.S_IEXEC)
    kit = tmp_path / "kit"
    (kit / "system").mkdir(parents=True, exist_ok=True)
    (kit / "system" / "lib-root.sh").write_text((SYSTEM / "lib-root.sh").read_text())
    env = dict(os.environ, KIT=str(kit), PATH=f"{b}:{os.environ['PATH']}")
    env.update(MAIPAI_HELPER_PATH=str(tmp_path / "no-helper"), AGENT_SSHD_DROPIN=str(tmp_path / "no-dropin.conf"),
               MAIPAI_SUDOERS=str(tmp_path / "no-sudoers"), MAIPAI_GRANT=str(tmp_path / "no-grant"))
    env.update(extra)
    r = subprocess.run(["bash", str(SYSTEM / name), "undo"], capture_output=True, text=True, env=env)
    return r, (log.read_text() if log.exists() else "")


def test_guest_undo_with_nothing_installed_is_a_clean_no_op(tmp_path):
    r, sudo = hook(tmp_path, "55-guest.sh")
    assert r.returncode == 0, r.stderr
    assert sudo == "" and "nothing installed" in r.stdout


def test_ssh_undo_with_no_drop_in_never_asks_the_helper(tmp_path):
    r, sudo = hook(tmp_path, "58-ssh-keys-only.sh")
    assert r.returncode == 0, r.stderr
    assert sudo == "" and "nothing to undo" in r.stdout


def test_ssh_undo_with_a_drop_in_still_asks_the_helper_to_remove_it(tmp_path):
    (tmp_path / "dropin.conf").write_text("PasswordAuthentication no\n")
    r, sudo = hook(tmp_path, "58-ssh-keys-only.sh", AGENT_SSHD_DROPIN=str(tmp_path / "dropin.conf"))
    assert "ssh-keys-only undo" in sudo


def test_root_helper_undo_when_it_was_never_installed_is_a_clean_no_op(tmp_path):
    r, sudo = hook(tmp_path, "90-root-helper.sh")
    assert r.returncode == 0, r.stderr
    assert sudo == "" and "not installed" in r.stdout


def test_root_helper_undo_still_refuses_to_lock_remote_management_out(tmp_path):
    helper = tmp_path / "helper"
    helper.write_text("#!/bin/bash\n")
    r, sudo = hook(tmp_path, "90-root-helper.sh", MAIPAI_HELPER_PATH=str(helper))     # installed, and the broad grant is gone
    assert r.returncode == 1 and "restore-grant" in r.stderr and sudo == ""


def test_brain_mode_stock_works_from_any_folder(tmp_path):
    """brain-mode.sh stock run from the home folder died at `import agent_service` (it needs the kit as the working folder)."""
    home = tmp_path / "home"
    kit = home / "maipai-agent"
    (kit / "originals").mkdir(parents=True)
    (kit / ".venv/bin").mkdir(parents=True)
    (kit / "originals/wake_up.wav.original").write_text("x")
    py = kit / ".venv/bin/python"
    py.write_text(f'#!/bin/bash\n[ "$PWD" = "{kit.resolve()}" ] || {{ echo "ModuleNotFoundError: agent_service" >&2; exit 1; }}\ntouch "{home}/wake-sound-restored"\n')
    py.chmod(0o755)
    (kit / "agent.env").write_text("AGENT_BRAIN_MODE=home\n")
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    for cmd in ("pkill", "curl", "setsid"):
        (fakebin / cmd).write_text("#!/bin/bash\nexit 0\n")
    (fakebin / "crontab").write_text("#!/bin/bash\n[ \"${1:-}\" = -l ] && exit 1\nexit 0\n")
    for p in fakebin.iterdir():
        p.chmod(0o755)
    elsewhere = home / "somewhere"
    elsewhere.mkdir()
    env = {"HOME": str(home), "PATH": f"{fakebin}:/usr/bin:/bin"}
    r = subprocess.run(["bash", str(MODE), "stock"], env=env, cwd=elsewhere, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert (home / "wake-sound-restored").exists() and "AGENT_BRAIN_MODE=stock" in (kit / "agent.env").read_text()
