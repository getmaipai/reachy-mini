# ruff: noqa: E501
"""Host setup and status commands."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import requests

from maipai_body.paths import data_dir, default_pairing_path
from maipai_body.robot_config import load_config


def main() -> int:
    parser = argparse.ArgumentParser(prog="reachy-mini")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="start the host")
    run.add_argument("--fake", action="store_true", help="run over the recorded fake body: no daemon, no hardware (for development)")
    commands.add_parser(
        "coding-token", help="make the coding companion token file and print where it is (never the token)"
    )
    commands.add_parser(
        "settings-token", help="print the token that logs a phone in to the settings page"
    )
    commands.add_parser("check", help="test the model and speech addresses in robot.toml")
    commands.add_parser("forget", help="unpair from Home (use before giving the robot away)")
    commands.add_parser("status", help="say what is running and what is not, per part")
    service = commands.add_parser("service", help="install the host as a service that starts at boot or login and restarts itself")
    service.add_argument("action", choices=["install", "status", "start", "stop", "logs", "uninstall", "update", "handover"])
    service.add_argument("--wait-pid", dest="wait_pid", type=int, default=0, help="for handover: the pid of the host that is handing over")
    service.add_argument("--from", dest="source", default=None, help="for update: a downloaded release folder (default: the latest release on github.com)")
    service.add_argument("--check", action="store_true", help="for update: download and verify the release, then stop without installing")
    service.add_argument("--allow-older", dest="allow_older", action="store_true", help="for update: install a signed release that is not newer than the installed host (to go back on purpose)")
    run_bench = commands.add_parser("bench-run", help="run the fixed 20-turn voice benchmark")
    run_bench.add_argument("--sim", action="store_true")
    run_bench.add_argument("--script", type=str)
    run_bench.add_argument("--firmware-label", default="reachy-mini")
    run_bench.add_argument("--play-device", help="host output device for prompt playback")
    analyze = commands.add_parser("bench-analyze", help="analyze a 48 kHz recording")
    analyze.add_argument("recording")
    analyze.add_argument(
        "--question-end",
        type=float,
        default=0.0,
        help="question end offset in seconds from recording start",
    )
    frames = commands.add_parser("bench-frames", help="analyze frame timestamps")
    frames.add_argument("frametimes")
    compare = commands.add_parser("bench-compare", help="compare two benchmark JSON files")
    compare.add_argument("a")
    compare.add_argument("b")
    endpoint = commands.add_parser("app-endpoint", help="point Pollen's conversation app at the hosted service or a local front, and say what is healthy")
    endpoint.add_argument("endpoint", choices=["hosted", "local", "status"])
    endpoint.add_argument("--robot-host", default=os.environ.get("MAIPAI_ROBOT_HOST", "").strip() or "reachy-mini.local", help="the robot's name or address (default: MAIPAI_ROBOT_HOST, else reachy-mini.local)")
    endpoint.add_argument("--front-host", dest="front_host", default=None, help="for local: the address of the front on this computer")
    args = parser.parse_args()
    if args.command == "bench-run":
        from maipai_body.measure.bench import markdown_table, run_sim, script_path

        if not args.sim:
            print(
                "Live robot timing needs an attached voice link. Use --sim or run this "
                "from the host service.",
                file=sys.stderr,
            )
            return 2
        data = run_sim(
            Path(args.script) if args.script else script_path(), firmware=args.firmware_label
        )
        target = Path("data/bench") / f"{args.firmware_label}-{data['date']}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data, indent=2) + "\n")
        target.with_suffix(".md").write_text(
            f"# Benchmark {args.firmware_label} {data['date']}\n\n{markdown_table(data)}\n"
        )
        print(markdown_table(data))
        print(f"Saved {target}")
        return 0
    if args.command == "bench-analyze":
        from maipai_body.measure.bench import analyze_recording

        print(
            json.dumps(
                analyze_recording(args.recording, question_end_s=args.question_end), indent=2
            )
        )
        return 0
    if args.command == "bench-frames":
        from maipai_body.measure.bench import analyze_frames

        print(json.dumps(analyze_frames(args.frametimes), indent=2))
        return 0
    if args.command == "bench-compare":
        from maipai_body.measure.bench import compare

        table, passed = compare(
            json.loads(Path(args.a).read_text()), json.loads(Path(args.b).read_text())
        )
        print(table)
        print(
            "PASS: comparison meets the pass line."
            if passed
            else "FAIL: comparison misses the pass line."
        )
        return 0 if passed else 1
    if args.command == "run":
        if args.fake:
            os.environ["MAIPAI_BODY"] = "fake"
        os.execv(sys.executable, [sys.executable, "-m", "maipai_body.app"])
        return 0
    if args.command == "service":
        from maipai_bot_host.service_cmd import Service
        if args.action == "handover":
            from maipai_bot_host.service_handover import run_helper

            return run_helper(args.wait_pid)
        if args.action == "update":
            from maipai_bot_host.host_update import run_update

            return run_update(args.source, check=args.check, allow_older=args.allow_older)

        service = Service()
        return {"install": service.install, "status": service.status, "start": service.start, "stop": service.stop, "logs": service.logs, "uninstall": service.uninstall}[args.action]()
    if args.command == "app-endpoint":
        from maipai_body.bodies.reachy_mini.app_endpoint import (
            FRONT_PORT,
            HOSTED_HEALTH_URL,
            AppEndpointError,
            front_health,
            hosted_health,
            set_endpoint,
            status,
        )

        robot_host = args.robot_host
        if args.endpoint == "status":
            print(json.dumps(status(robot_host, front_host=args.front_host)))
            return 0
        try:
            changed = set_endpoint(robot_host, args.endpoint, front_host=args.front_host)
        except AppEndpointError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        where = "the hosted service" if changed["endpoint"] == "hosted" else f"the local front on {changed['front_host']}:{changed['front_port']}"
        print(f"The app now points at {where}.")
        print(f"Hosted service healthy: {'yes' if hosted_health() else 'no'} ({HOSTED_HEALTH_URL})")
        if changed["front_host"]:
            print(
                f"Local front healthy: {'yes' if front_health(changed['front_host'], changed['front_port'] or FRONT_PORT) else 'no'} "
                f"({changed['front_host']}:{changed['front_port']})"
            )
        return 0
    config = load_config()
    if args.command == "coding-token":
        from maipai_packages.coding_companion.server import AgentAuth, default_token_path

        path = default_token_path(data_dir())
        AgentAuth(path)
        print(f"Coding companion token file: {path}")
        print("A hook reads the token from that file and posts JSON to http://127.0.0.1:8052/status with Authorization: Bearer <token>.")
        print('Body: {"state": "working" | "waiting" | "finished", "kind": "permission" | "question", "project": "name"}')
        return 0
    if args.command == "settings-token":
        from maipai_bot_host.local_guard import SettingsAuth

        token = SettingsAuth(data_dir() / "settings-token").token
        print(f"Settings token: {token}")
        print("On your phone open http://<this computer's address>:8051/settings?token=<the token> once.")
        if not config.settings.lan:
            print("The page is still local only. Set lan = true under [settings] in robot.toml, restart the host, then use the address above.")
        print("Anyone on your Wi-Fi who learns the token can change the robot's settings: keep it private.")
        return 0
    if args.command == "check":
        return _check(config)
    if args.command == "forget":
        from maipai_bot_host.link import PairingStore

        PairingStore(default_pairing_path()).clear()
        print("The robot is unpaired from Home. Pair it again from Home when you want it back.")
        return 0
    from maipai_body.bodies.reachy_mini.daemon_reach import (
        DaemonUnreachable,
        daemon_host,
        read_daemon,
    )

    try:
        robot = read_daemon()
        print(f"Robot: {daemon_host()}, daemon {robot.version} {robot.state}, motors {robot.control_mode}, state read {robot.state_read_ms:.0f} ms")
    except DaemonUnreachable as exc:
        print(f"Robot: {exc}")
    from maipai_bot_host.health import fetch_health, render_text

    health = fetch_health()
    if health is not None:
        print(render_text(health))
        return 0 if health["state"] == "ok" else 1
    print("The host is not running. Start it with `reachy-mini service start` (or `reachy-mini run`), and see `reachy-mini service status`.")
    print(f"Brain: {config.brain}")
    from maipai_bot_host.link import PairingStore

    pairing = PairingStore(default_pairing_path()).load()
    print(f"Paired with Home: {'yes, ' + pairing.base_url if pairing is not None else 'no'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


def _reachable(url: str, headers: dict[str, str] | None = None) -> str | None:
    """None when the address answers, else the plain reason it does not."""
    try:
        requests.get(url, headers=headers, timeout=5)
    except requests.RequestException as exc:
        return f"cannot be reached ({type(exc).__name__}); check the address and that the program is running"
    return None


def _check(config) -> int:
    """Test each address in robot.toml and say in plain words what is wrong."""
    from maipai_bot_host.brain.own_llm import _endpoint

    problems = 0
    print(f"Brain: {config.brain}")
    if config.brain == "home":
        print("Home is the brain: Home must be reachable and the robot paired with it.")
        return 0
    llm = config.llm
    if not llm.url:
        print("url: not set. Set url under [llm] in robot.toml to your model's address.")
        return 1
    key_name = llm.api_key_env
    headers = None
    if key_name:
        import os

        value = os.environ.get(key_name)
        if not value:
            print(f"api_key_env: the variable {key_name} is empty. Export it before you run the host.")
            problems += 1
        else:
            headers = {"Authorization": f"Bearer {value}"}
    why = _reachable(_endpoint(llm.url, "/v1/models"), headers)
    print("url: ok" if why is None else f"url: {why}")
    problems += why is not None
    for name, value, folder in (
        ("stt_url", llm.stt_url, llm.stt_model_dir),
        ("tts_url", llm.tts_url, llm.tts_model),
    ):
        if value:
            why = _reachable(value)
            print(f"{name}: ok" if why is None else f"{name}: {why}")
            problems += why is not None
        elif folder:
            print(f"{name}: not set; the built-in engine uses the model you named")
        else:
            print(
                f"{name}: not set and no built-in model named. Set {name} under [llm], or the "
                "built-in model folder, or the robot cannot "
                + ("hear you." if name == "stt_url" else "speak.")
            )
            problems += 1
    return 1 if problems else 0
