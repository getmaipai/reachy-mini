"""Install or remove the Local Mini tier on this computer through bot-host's own brain setup, and measure it.

Usage (run with the host release's Python, which has maipai_bot_host):
  python mini_install.py install TIER FOLDER     install TIER (tiny|small|medium|large) into FOLDER, run 3 typed turns, print one JSON line
  python mini_install.py remove FOLDER           stop the model server and remove the bundle
Prints a JSON line: tier, rss_gb, first_token_s, turns, non_lan (outside connections of the model processes), tiers_offered.
The install itself downloads from the internet (pinned, checksummed by bot-host); `non_lan` is sampled only while the turns run.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import maipai_body  # noqa: F401  (configures the body's identity and services, including the asset directory bot-host asks for)
from maipai_bot_host.brain_setup import catalog, runner
from maipai_bot_host.brain_setup.controller import BrainSetup

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brain_egress import non_lan_peers  # noqa: E402


def rss_gb(pid_pattern):
    out = subprocess.run(["pgrep", "-f", pid_pattern], capture_output=True, text=True).stdout.split()
    total_kb = 0
    for pid in out:
        ps = subprocess.run(["ps", "-o", "rss=", "-p", pid], capture_output=True, text=True).stdout.strip()
        total_kb += int(ps) if ps.isdigit() else 0
    return total_kb / 1024 / 1024, out


def wait_ready(setup, limit_s=3600):
    start = time.monotonic()
    while time.monotonic() - start < limit_s:
        state = setup.installer.state()
        if state.get("state") in ("ready", "failed", "stopped"):
            return state
        time.sleep(5)
    return {"state": "failed", "message": "the install did not finish within an hour"}


def main(argv):
    action = argv[1]
    folder = Path(argv[-1])
    setup = BrainSetup(folder / "robot.toml", folder / "stack")
    if action == "remove":
        setup.remove()
        print(json.dumps({"removed": True}))
        return 0
    tier = argv[2]
    if setup.installer.installed() and setup.installer.installed_choice() == tier:
        started = {"ok": True}
    else:
        started = setup.install(tier)
    if not started.get("ok"):
        print(json.dumps({"error": started.get("error", "install refused")}))
        return 1
    state = wait_ready(setup)
    if state.get("state") != "ready":
        print(json.dumps({"error": state.get("message", "install failed"), "state": state.get("state")}))
        return 1
    for flag in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_DATASETS_OFFLINE"):
        os.environ[flag] = "1"   # after the install, no model process may fetch anything
    paths = setup.installer.paths(tier)
    setup.llama.start(paths["server"], paths["model"])
    base = "http://127.0.0.1:%d" % catalog.LLAMA_PORT
    if not runner.wait_until_up(base):
        print(json.dumps({"error": "the model server did not start"}))
        return 1
    firsts = []
    peers = set()
    for _ in range(3):
        turn = setup._measure(base, catalog.MODEL_NAMES[tier])
        firsts.append(turn.get("model_first_word_s", 0.0))
        peers |= set(non_lan_peers(["llama-server"]))
    rss, pids = rss_gb("llama-server")
    print(json.dumps({
        "tier": tier, "rss_gb": round(rss, 2), "first_token_s": round(sorted(firsts)[len(firsts) // 2], 2),
        "turns": len(firsts), "non_lan": len(peers), "peers": sorted(peers), "tiers_offered": len(catalog.VISIBLE_CHOICES),
    }))
    setup.llama.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
