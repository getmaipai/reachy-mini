"""C10: a hung or oversized agent is ended and started again, port rules load early in boot, and no firewall file flushes the ruleset."""
import os
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
AGENT = ROOT / "agent"


def robot(tmp_path, service):
    """A scratch home with the real run.sh and hang guard, a stand-in service, and a stand-in flock (a Mac has none)."""
    home = tmp_path / "home"
    kit = home / "maipai-agent"
    (kit / "system").mkdir(parents=True)
    (kit / ".venv/bin").mkdir(parents=True)
    os.symlink(sys.executable, kit / ".venv/bin/python")
    shutil.copy(AGENT / "run.sh", kit / "run.sh")
    shutil.copy(AGENT / "system/hang-guard.py", kit / "system/hang-guard.py")
    (kit / "governor.sh").write_text("exit 0\n")
    (kit / "agent_service.py").write_text(service)
    fake = tmp_path / "fakebin"
    fake.mkdir()
    (fake / "flock").write_text('#!/bin/bash\nshift 3\nexec "$@"\n')
    (fake / "flock").chmod(0o755)
    env = dict(os.environ, HOME=str(home), PATH=f"{fake}:{os.environ['PATH']}")
    return kit, env


def start(kit, env, **extra):
    return subprocess.run(["bash", str(kit / "run.sh")], env=dict(env, **extra), capture_output=True, text=True, timeout=60)


STUCK = '''import pathlib, sys, threading, time
here = pathlib.Path(__file__).parent
with open(here / "starts", "a") as f:
    f.write("start\\n")
if __name__ == "__main__":
    for _ in range(5):
        time.sleep(0.05)
    lock = threading.Lock(); lock.acquire(); lock.acquire()   # hung for good
'''


def test_plan_c10_a_hung_service_is_ended_and_started_again(tmp_path):
    kit, env = robot(tmp_path, STUCK)
    for _ in range(2):   # the job runs every 5 minutes: each run gets a fresh service once the hung one is gone
        assert start(kit, env, AGENT_HANG_S="1").returncode != 0
    assert (kit / "starts").read_text() == "start\nstart\n"
    assert "Timeout" in (kit / "agent.log").read_text() and "agent_service.py" in (kit / "agent.log").read_text()


def test_plan_c10_a_healthy_service_is_left_alone_and_keeps_its_arguments(tmp_path):
    kit, env = robot(tmp_path, 'import sys, time\nfor _ in range(40):\n    time.sleep(0.05)\nprint("done", sys.argv[0].endswith("hang-guard.py"), __name__, flush=True)\n')
    r = start(kit, env, AGENT_HANG_S="1")
    assert r.returncode == 0, (kit / "agent.log").read_text()
    assert "done True __main__" in (kit / "agent.log").read_text()


def test_plan_c10_a_service_over_its_memory_cap_is_ended(tmp_path):
    kit, env = robot(tmp_path, "import time\ntime.sleep(30)\n")
    assert start(kit, env, AGENT_MEM_MAX_MB="1").returncode != 0
    assert "over AGENT_MEM_MAX_MB=1" in (kit / "agent.log").read_text()


def test_plan_c10_configure_render_flushes_nothing_and_writes_nothing():
    r = subprocess.run(["bash", str(ROOT / "scripts/robot-conf/configure.sh"), "render", "192.0.2.10", "192.0.2.1", "192.0.2.0/24"],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert "flush ruleset" not in r.stdout
    assert "table inet maipai {" in r.stdout and "policy drop;" in r.stdout and "192.0.2.10" in r.stdout


def boot_sync(tmp_path, rules=None, confirmed=True):
    kitdir, root = tmp_path / "kitdir", tmp_path / "root"
    kitdir.mkdir(exist_ok=True)
    marker = kitdir / ".ports-confirmed"
    marker.touch() if confirmed else marker.unlink(missing_ok=True)
    if rules is not None:
        (kitdir / "maipai-input.rules").write_text(rules)
    env = dict(os.environ, MAIPAI_SYSTEM_DRY="1", MAIPAI_SYSTEM_KITDIR=str(kitdir), MAIPAI_BOOT_ROOT=str(root))
    r = subprocess.run(["bash", str(AGENT / "system/maipai-system"), "boot-rules", "sync"], env=env, capture_output=True, text=True, timeout=30)
    return r, root / "etc/maipai-boot/input.nft", root / "etc/systemd/system/maipai-boot-rules.service"


RULES = "table inet maipai_input\ndelete table inet maipai_input\ntable inet maipai_input {\n  chain input { type filter hook input priority -10; policy accept; }\n}\n"


def test_plan_c10_confirmed_port_rules_load_before_the_network(tmp_path):
    r, copy, unit = boot_sync(tmp_path, RULES)
    assert r.returncode == 0, r.stderr
    assert copy.read_text() == RULES
    text = unit.read_text()
    assert "Before=network-pre.target" in text and "nft -f /etc/maipai-boot/input.nft" in text and "flush" not in text
    assert "enable maipai-boot-rules.service" in r.stdout


def test_plan_c10_unconfirmed_or_foreign_rules_never_load_at_boot(tmp_path):
    r, copy, unit = boot_sync(tmp_path, RULES, confirmed=False)
    assert r.returncode == 0 and not copy.exists() and not unit.exists()
    r, copy, unit = boot_sync(tmp_path, "flush ruleset\n" + RULES)
    assert r.returncode != 0 and not copy.exists() and not unit.exists()


def test_plan_c10_ports_hook_syncs_the_boot_rules_and_survives_an_older_helper(tmp_path):
    kit = tmp_path / "maipai-agent"
    (kit / "system").mkdir(parents=True)
    shutil.copy(AGENT / "system/maipai-input.nft", kit / "system/maipai-input.nft")
    (kit / ".ports-confirmed").touch()
    fake = tmp_path / "bin"
    fake.mkdir()
    log = tmp_path / "helper.log"
    helper = tmp_path / "helper"
    helper.write_text(f'#!/bin/bash\necho "$*" >> {log}\n[ "$1" != boot-rules ]\n')   # version 5: no boot-rules
    for name, body in (("sudo", 'shift; exec "$@"'), ("crontab", "cat >/dev/null")):
        (fake / name).write_text(f"#!/bin/bash\n{body}\n")
        (fake / name).chmod(0o755)
    helper.chmod(0o755)
    env = dict(os.environ, KIT=str(kit), HOME=str(tmp_path), PATH=f"{fake}:{os.environ['PATH']}",
               MAIPAI_HELPER_PATH=str(helper), MAIPAI_REACHY_ADMIN_ADDRESSES="192.0.2.10")
    r = subprocess.run(["bash", str(AGENT / "system/20-ports.sh"), "apply"], env=env, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert "boot-rules sync" in log.read_text() and "needs version 6" in r.stdout
