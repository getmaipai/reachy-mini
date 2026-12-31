"""F10: agent/install.sh and scripts/agent-deploy.sh place the same files, and the host installer removes no other app."""
import os
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]


def run(tmp_path, args, **extra):
    fake = tmp_path / "fakebin"
    fake.mkdir(exist_ok=True)
    for name in ("crontab", "pkill", "sudo"):   # no system hook can touch this computer
        (fake / name).write_text("#!/bin/bash\nexit 0\n")
        (fake / name).chmod(0o755)
    env = dict(os.environ, PATH=f"{fake}:{os.environ['PATH']}", **extra)
    env.pop("AGENT_SRC", None)
    return subprocess.run(["bash", *args], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)


def kit_files(home):
    kit = home / "maipai-agent"
    skip = {"agent.env", "DEPLOYED"}
    return {str(p.relative_to(kit)): p.read_bytes() for p in kit.rglob("*")
            if p.is_file() and p.name not in skip and p.relative_to(kit).parts[0] not in (".prev", ".stage")}


def test_plan_f10_install_places_the_same_files_as_a_deploy(tmp_path):
    installed, deployed = tmp_path / "installed", tmp_path / "deployed"
    installed.mkdir(); deployed.mkdir()
    (deployed / "maipai-agent").mkdir()
    (deployed / "maipai-agent/agent.env").write_text("AGENT_BRAIN_MODE=stock\n")   # Stock: no system change is applied
    a = run(tmp_path, ["agent/install.sh", "--local", str(installed)])
    b = run(tmp_path, ["scripts/agent-deploy.sh", "--local", str(deployed)], MAIPAI_REACHY_ADMIN_ADDRESSES="192.0.2.10")
    assert a.returncode == 0, a.stdout + a.stderr
    assert b.returncode == 0, b.stdout + b.stderr
    assert kit_files(installed) == kit_files(deployed)
    kit = installed / "maipai-agent"
    assert os.access(kit / "run.sh", os.X_OK)
    assert "manifest=" in (kit / "DEPLOYED").read_text()
    v = run(tmp_path, ["scripts/agent-deploy.sh", "--local", str(installed), "--verify"])
    assert v.returncode == 0 and "hashes=ok" in v.stdout, v.stdout + v.stderr


def test_plan_f10_host_installer_removes_no_other_app(tmp_path):
    wheel = tmp_path / "maipai_reachy_mini-0.0.1-py3-none-any.whl"
    house = tmp_path / "maipai_reachy_mini-0.0.1-wheelhouse-aarch64-cp312.tar"
    for f in (wheel, house, pathlib.Path(f"{wheel}.sha256"), pathlib.Path(f"{house}.sha256")):
        f.write_text("x\n")
    fake = tmp_path / "fakebin"
    fake.mkdir()
    log = tmp_path / "remote.log"
    # every remote command and anything piped to it is recorded; nothing leaves this computer
    (fake / "ssh").write_text(f'#!/bin/bash\necho "$*" >> {log}\ncase "$*" in *"pip show"*) echo 1.11.0 ;; *python3\\ -*|*"bash -s"*) cat >> {log} ;; esac\n')
    for name, body in (("scp", ""), ("sha256sum", ""), ("shasum", ""), ("rg", "cat >/dev/null"), ("tar", "")):
        (fake / name).write_text(f"#!/bin/bash\n{body}\nexit 0\n")
    for f in fake.iterdir():
        f.chmod(0o755)
    settings = dict(MAIPAI_REACHY_HUB_ADDRESS="192.0.2.10", MAIPAI_REACHY_ROUTER_ADDRESS="192.0.2.1", MAIPAI_REACHY_SUBNET="192.0.2.0/24")
    for flags in ([], ["--dry-run"]):
        r = run(tmp_path, ["scripts/install-reachy.sh", *flags, "192.0.2.30", str(wheel)], **settings)
        assert r.returncode == 0, r.stdout + r.stderr
        for text in (log.read_text(), r.stdout):
            assert "/remove/" not in text and "list-available" not in text
    assert "startup-app" in log.read_text()
