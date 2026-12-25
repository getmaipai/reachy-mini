"""Turning SSH password login off: the helper writes one fixed drop-in and removes it when sshd disagrees; the hook proves a key login first and reverts when it fails."""
import os
import pathlib
import stat
import subprocess

SYSTEM = pathlib.Path(__file__).resolve().parents[1] / "system"
CONF = SYSTEM / "maipai-keys-only.conf"
HOOK = SYSTEM / "58-ssh-keys-only.sh"
EXISTING_KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEXISTINGKEYBODYFORTESTSONLY0000000000 owner-laptop\n"


def script(path, body):
    path.write_text("#!/bin/bash\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def stub_bin(tmp_path, sshd_t=0, sshd_T="passwordauthentication no\n", reload_rc=0):
    """sshd and systemctl stand-ins that log their calls; sshd -T prints what the test says."""
    b = tmp_path / "bin"
    b.mkdir(exist_ok=True)
    log = tmp_path / "calls.log"
    script(b / "sshd", f'echo "sshd $*" >> {log}\ncase "$1" in -t) exit {sshd_t} ;; -T) printf "{sshd_T}" ;; esac\n')
    script(b / "systemctl", f'echo "systemctl $*" >> {log}\nexit {reload_rc}\n')
    return b, log


def helper(tmp_path, *args, **stub):
    b, log = stub_bin(tmp_path, **stub)
    d = tmp_path / "sshd_config.d"
    env = dict(os.environ, PATH=f"{b}:{os.environ['PATH']}", MAIPAI_SSHD_DIR=str(d))
    env.pop("MAIPAI_SYSTEM_DRY", None)
    r = subprocess.run(["bash", str(SYSTEM / "maipai-system"), *args], capture_output=True, text=True, env=env)
    return r, d / "00-maipai-keys-only.conf", (log.read_text().splitlines() if log.exists() else [])


def test_helper_writes_exactly_the_repo_file_then_checks_and_reloads(tmp_path):
    r, conf, calls = helper(tmp_path, "ssh-keys-only", "apply")
    assert r.returncode == 0, r.stderr
    assert conf.read_text() == CONF.read_text()
    assert calls == ["sshd -t", "sshd -T", "systemctl reload ssh"]
    text = CONF.read_text()
    for line in ("PasswordAuthentication no", "KbdInteractiveAuthentication no", "PubkeyAuthentication yes"):
        assert line in text.splitlines()


def test_helper_apply_twice_gives_the_same_file(tmp_path):
    helper(tmp_path, "ssh-keys-only", "apply")
    r, conf, _ = helper(tmp_path, "ssh-keys-only", "apply")
    assert r.returncode == 0 and conf.read_text() == CONF.read_text()


def test_helper_removes_the_drop_in_when_sshd_rejects_the_config(tmp_path):
    r, conf, calls = helper(tmp_path, "ssh-keys-only", "apply", sshd_t=1)
    assert r.returncode == 2 and not conf.exists()
    assert "rejected" in r.stderr
    assert "systemctl reload ssh" not in calls          # a bad config is never loaded


def test_helper_removes_the_drop_in_when_sshd_does_not_read_the_folder(tmp_path):
    r, conf, calls = helper(tmp_path, "ssh-keys-only", "apply", sshd_T="passwordauthentication yes\n")
    assert r.returncode == 2 and not conf.exists()
    assert "Include" in r.stderr and "systemctl reload ssh" not in calls


def test_helper_undo_removes_it_and_reloads(tmp_path):
    helper(tmp_path, "ssh-keys-only", "apply")
    r, conf, calls = helper(tmp_path, "ssh-keys-only", "undo")
    assert r.returncode == 0 and not conf.exists()
    assert calls[-1] == "systemctl reload ssh"


def test_helper_takes_no_other_argument_and_is_version_4(tmp_path):
    assert helper(tmp_path, "ssh-keys-only")[0].returncode == 2
    assert helper(tmp_path, "ssh-keys-only", "apply; rm -rf /")[0].returncode == 2
    assert helper(tmp_path, "version")[0].stdout.strip() == "4"
    dry = subprocess.run(["bash", str(SYSTEM / "maipai-system"), "ssh-keys-only", "apply"], capture_output=True, text=True, env=dict(os.environ, MAIPAI_SYSTEM_DRY="1"))
    assert dry.returncode == 0 and "would write" in dry.stdout and "00-maipai-keys-only.conf" in dry.stdout


def run_hook(tmp_path, action="apply", key_rc=0, helper_version="4", pw_out="pollen@127.0.0.1: Permission denied (publickey).", env_on=True, keys=EXISTING_KEY, **extra):
    """The hook with a fake sudo (records the helper calls), a fake ssh (key login and password probe) and a real ssh-keygen."""
    b = tmp_path / "hbin"
    b.mkdir(exist_ok=True)
    sudo_log = tmp_path / "sudo.log"
    script(b / "sudo", f'case "$*" in *" version") echo {helper_version}; exit 0 ;; esac\nprintf "%s\\n" "$*" >> {sudo_log}\nexit 0\n')
    script(b / "ssh", f'case "$*" in *PubkeyAuthentication=no*) echo "{pw_out}"; exit 255 ;; *) exit {key_rc} ;; esac\n')
    kit = tmp_path / "kit"
    (kit / "system").mkdir(parents=True, exist_ok=True)
    (kit / "system" / "lib-root.sh").write_text((SYSTEM / "lib-root.sh").read_text())
    (kit / "system" / "maipai-system").write_text("")
    if env_on:
        (kit / "agent.env").write_text("AGENT_SSH_KEYS_ONLY=1\n")
    auth = tmp_path / "authorized_keys"
    auth.write_text(keys)
    env = dict(os.environ, KIT=str(kit), PATH=f"{b}:{os.environ['PATH']}", MAIPAI_HELPER_PATH="/nonexistent/helper", AGENT_AUTHORIZED_KEYS=str(auth), **extra)
    r = subprocess.run(["bash", str(HOOK), action], capture_output=True, text=True, env=env)
    calls = [c.split("maipai-system ")[-1] for c in (sudo_log.read_text().splitlines() if sudo_log.exists() else [])]
    return r, calls, auth


def test_hook_is_off_until_agent_env_asks(tmp_path):
    r, calls, auth = run_hook(tmp_path, env_on=False, AGENT_SSHD_DROPIN=str(tmp_path / "none.conf"))
    assert r.returncode == 0 and "left as is" in r.stdout
    assert calls == [] and auth.read_text() == EXISTING_KEY


def test_hook_flag_unset_writes_no_drop_in_and_leaves_ssh_alone(tmp_path):
    conf = tmp_path / "dropin.conf"
    r, calls, _ = run_hook(tmp_path, env_on=False, AGENT_SSHD_DROPIN=str(conf))
    assert r.returncode == 0 and calls == [] and not conf.exists()


def test_hook_flag_removed_after_it_was_set_runs_undo(tmp_path):
    conf = tmp_path / "dropin.conf"
    conf.write_text("PasswordAuthentication no\n")        # left by an earlier run
    r, calls, _ = run_hook(tmp_path, env_on=False, AGENT_SSHD_DROPIN=str(conf))
    assert r.returncode == 0, r.stderr
    assert calls == ["ssh-keys-only undo"] and "password login is back" in r.stdout


def test_hook_refuses_when_no_key_is_authorized(tmp_path):
    r, calls, _ = run_hook(tmp_path, keys="# nothing here\n")
    assert r.returncode != 0 and "lock everyone out" in r.stderr
    assert calls == []                                   # the helper was never asked


def test_hook_keeps_the_change_when_key_login_works_and_password_is_refused(tmp_path):
    r, calls, auth = run_hook(tmp_path)
    assert r.returncode == 0, r.stderr
    assert calls == ["ssh-keys-only apply"]
    assert auth.read_text() == EXISTING_KEY             # the throwaway check key is gone again


def test_hook_reverts_when_the_key_login_fails(tmp_path):
    r, calls, auth = run_hook(tmp_path, key_rc=255)
    assert r.returncode != 0 and "removed" in r.stderr
    assert calls == ["ssh-keys-only apply", "ssh-keys-only undo"]
    assert auth.read_text() == EXISTING_KEY


def test_hook_reverts_when_a_password_is_still_offered(tmp_path):
    r, calls, auth = run_hook(tmp_path, pw_out="pollen@127.0.0.1: Permission denied (publickey,password).")
    assert r.returncode != 0 and "still offered" in r.stderr
    assert calls == ["ssh-keys-only apply", "ssh-keys-only undo"]
    assert auth.read_text() == EXISTING_KEY


def test_hook_undo_asks_the_helper_to_remove_it(tmp_path):
    conf = tmp_path / "dropin.conf"
    conf.write_text("PasswordAuthentication no\n")
    r, calls, _ = run_hook(tmp_path, "undo", env_on=False, AGENT_SSHD_DROPIN=str(conf))
    assert r.returncode == 0 and calls == ["ssh-keys-only undo"]
    (tmp_path / "second").mkdir()
    gone = run_hook(tmp_path / "second", "undo", env_on=False, AGENT_SSHD_DROPIN=str(tmp_path / "none.conf"))     # nothing to undo: the helper is not asked
    assert gone[0].returncode == 0 and gone[1] == []


def test_hook_waits_instead_of_failing_while_the_helper_is_older_than_version_4(tmp_path):
    r, calls, auth = run_hook(tmp_path, helper_version="3")
    assert r.returncode == 0, r.stderr                  # a failing hook would roll the whole deploy back
    assert "waiting for the owner" in r.stdout and calls == [] and auth.read_text() == EXISTING_KEY
