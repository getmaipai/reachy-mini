"""The port rules hook renders correct nft text and refuses to run without an admin address; the egress counter ignores LAN and CLOSE-WAIT."""
import importlib.util
import os
import pathlib
import subprocess

AGENT_DIR = pathlib.Path(__file__).resolve().parents[1]
SYSTEM = AGENT_DIR / "system"


def hook(tmp_path, action, **env):
    (tmp_path / "system").mkdir(exist_ok=True)
    (tmp_path / "system" / "maipai-input.nft").write_text((SYSTEM / "maipai-input.nft").read_text())
    full = dict(os.environ, KIT=str(tmp_path), **env)
    return subprocess.run(["bash", str(SYSTEM / "20-ports.sh"), action], capture_output=True, text=True, env=full)


def test_render_puts_each_family_in_its_set(tmp_path):
    out = hook(tmp_path, "render", MAIPAI_REACHY_ADMIN_ADDRESSES="192.0.2.10 fe80::1", MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20")
    assert out.returncode == 0, out.stderr
    assert "elements = { 192.0.2.10 }" in out.stdout
    assert "elements = { 192.0.2.10, 192.0.2.20 }" in out.stdout
    assert "elements = { fe80::1 }" in out.stdout
    assert "@SETS@" not in out.stdout


def test_hub_alone_never_gets_ssh(tmp_path):
    out = hook(tmp_path, "render", MAIPAI_REACHY_ADMIN_ADDRESSES="192.0.2.10", MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20").stdout
    admin4 = [line for line in out.splitlines() if "set admin4" in line][0]
    assert "192.0.2.20" not in admin4


def test_no_admin_address_refuses(tmp_path):
    for action in ("pre-deploy", "apply"):
        r = hook(tmp_path, action, MAIPAI_REACHY_ADMIN_ADDRESSES="", MAIPAI_REACHY_HUB_ADDRESS="192.0.2.20")
        assert r.returncode != 0 and "admin" in r.stderr


def test_junk_addresses_are_dropped(tmp_path):
    out = hook(tmp_path, "render", MAIPAI_REACHY_ADMIN_ADDRESSES="192.0.2.10 ;rm -rf bad", MAIPAI_REACHY_HUB_ADDRESS="").stdout
    assert "rm -rf" not in out and "elements = { 192.0.2.10 }" in out


def test_egress_counter_ignores_lan_and_close_wait():
    spec = importlib.util.spec_from_file_location("egress_watch", AGENT_DIR.parent / "scripts" / "robot" / "egress_watch.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    text = "\n".join([
        "State Recv-Q Send-Q Local Peer",
        "CLOSE-WAIT 25 0 192.0.2.5:51276 8.8.4.4:443",
        "ESTAB 0 0 192.0.2.5:40000 192.0.2.10:8080",
        "ESTAB 0 0 192.0.2.5:40001 8.8.8.8:443",
        "ESTAB 0 0 [fe80::1]:22 [fe80::2]:64280",
    ])
    assert mod.peers_from_ss(text) == ["8.8.8.8"]
