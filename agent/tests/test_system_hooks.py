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


def tailscale_hook(tmp_path, action, **env):
    bindir = tmp_path / "bin"
    bindir.mkdir(exist_ok=True)
    (bindir / "sudo").write_text("#!/bin/bash\nprintf '%s\\n' \"$*\" >> \"$SUDO_LOG\"\nexit 0\n")
    (bindir / "sudo").chmod(0o755)
    full = dict(os.environ, KIT=str(tmp_path), PATH=f"{bindir}:{os.environ['PATH']}", SUDO_LOG=str(tmp_path / "sudo.log"), **env)
    return subprocess.run(["bash", str(SYSTEM / "70-tailscale.sh"), action], capture_output=True, text=True, env=full)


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


def test_telemetry_off_waits_for_a_daemon_that_is_still_restarting(tmp_path):
    """The installer restarts the daemon just before this hook; the hook waits for it and does not fail the install."""
    import http.server
    import json
    import socket
    import threading

    state = {"enabled": True}
    config = tmp_path / ".config" / "reachy_mini" / "daemon_config.json"
    config.parent.mkdir(parents=True)

    class Daemon(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self):
            body = json.dumps(state).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self._send()

        def do_PUT(self):
            state["enabled"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["enabled"]
            config.write_text(json.dumps({"telemetry_enabled": state["enabled"]}))
            self._send()

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    def late():
        server = http.server.HTTPServer(("127.0.0.1", port), Daemon)
        threading.Thread(target=server.serve_forever, daemon=True).start()

    threading.Timer(2.5, late).start()     # the daemon answers only after the hook has started
    env = dict(os.environ, HOME=str(tmp_path), TELEMETRY_API=f"http://127.0.0.1:{port}/api/telemetry", TELEMETRY_WAIT_S="20")
    r = subprocess.run(["bash", str(SYSTEM / "10-telemetry-off.sh"), "apply"], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert "telemetry: off" in r.stdout and state["enabled"] is False


def test_telemetry_off_says_what_to_do_when_the_daemon_never_answers(tmp_path):
    env = dict(os.environ, HOME=str(tmp_path), TELEMETRY_API="http://127.0.0.1:9/api/telemetry", TELEMETRY_WAIT_S="2")
    r = subprocess.run(["bash", str(SYSTEM / "10-telemetry-off.sh"), "apply"], capture_output=True, text=True, env=env)
    assert r.returncode == 1 and "did not answer" in r.stderr and "run the install again" in r.stderr


def test_plan_jw2_tailscale_undo_keeps_the_login(tmp_path):
    r = tailscale_hook(tmp_path, "undo")
    assert r.returncode == 0, r.stderr
    sudo_log = (tmp_path / "sudo.log").read_text()
    assert "tailscale logout" not in sudo_log, "undo must not log out of the tailnet"
    assert "tailscale-down" not in sudo_log
    helper = subprocess.run(
        ["bash", str(SYSTEM / "maipai-system"), "tailscale-stop"],
        capture_output=True, text=True, env=dict(os.environ, MAIPAI_SYSTEM_DRY="1"))
    assert helper.stdout.strip() == "would run: tailscale down"
    assert "logout" not in helper.stdout
