"""The dashboard's link to the agent kit on the robot, over SSH.

It reads ``~/maipai-agent`` on the robot, rewrites ``agent.env`` and runs the kit scripts.
Standard library only.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import time
from pathlib import Path

from maipai_bot_host import linux_health

READ_ENV = "cat ~/maipai-agent/agent.env"
READ_MODE_SCRIPT = "cat ~/maipai-agent/brain-mode.sh"
CHECK_RUNNING = "pgrep -f 'maipai-agent/agent_service[.]py'"
WRITE_ENV = "cat > ~/maipai-agent/agent.env.new && mv ~/maipai-agent/agent.env.new ~/maipai-agent/agent.env"
RESTART_KIT = (
    "pkill -f 'maipai-agent/agent_service[.]py'; pkill -f 'maipai-agent/wake_listener[.]py'; sleep 1; "
    "setsid nohup ~/maipai-agent/run.sh >/dev/null 2>&1 < /dev/null &"
)
SILENT_START = "bash ~/maipai-agent/silent-start.sh"
# The robot's clock and its one current room value, from memory (agent/room_file.py). A missing file prints only the clock.
READ_ROOM = "date +%s; cat /dev/shm/maipai-mind/room.json 2>/dev/null; true"

HEALTH_TTL = 10.0
HEALTH_SCRIPT = linux_health.script(
    services=["reachy-mini-daemon.service", "gpio-shutdown-daemon.service"],
    processes={"MaiPai Agent": "maipai-agent/agent_service[.]py"},
    logs={"kit": "~/maipai-agent/agent.log", "home link": "~/maipai-agent/home.log", "wake word": "~/maipai-agent/wake.log"},
)

MODE_ORDER = ("stock", "agent", "home")
HOST_RE = re.compile(r"^[A-Za-z0-9.:-]+$")
KEY_RE = re.compile(r"^([A-Z][A-Z0-9_]*)=(.*)$")
USAGE_MARKER = "usage: brain-mode.sh"


class Setting:
    """One agent.env key: its type, its range, and what it means when agent.env stays quiet."""

    def __init__(self, kind: str, low, high, default, note: str) -> None:
        self.kind = kind
        self.low = low
        self.high = high
        self.default = default
        self.note = note


SETTINGS = {
    "AGENT_BOOT_TO_CHAT": Setting("flag", 0, 1, 0, "start straight into chat"),
    "AGENT_AUTO_SLEEP_MIN": Setting("int", 0, 240, 10, "minutes before the kit sleeps"),
    "AGENT_WAKE_WORD": Setting("flag", 0, 1, 1, "answer to the wake word"),
    "AGENT_WAKE_THRESHOLD": Setting("float", 0.2, 0.95, 0.7, "how sure the wake word must be"),
    "AGENT_SILENT_START": Setting("flag", 0, 1, 1, "start the kit without speech"),
    "AGENT_VOLUME": Setting("int", 0, 100, 100, "speaker volume percent"),
}


def _ssh_argv(host: str, key: str | None, command: str):
    """Build the standard kit SSH argv for a command or stream."""
    argv = ["ssh"]
    if key:
        path = Path(key).expanduser()
        if path.exists():
            argv += ["-i", str(path)]
    argv += ["-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "AddressFamily=inet", f"pollen@{host}", command]
    return argv


def _default_runner(host: str, key: str | None):
    """Run one command on the robot over ssh and hand back ``(returncode, stdout, stderr)``."""

    def run(command: str, stdin: str | None = None, timeout: float = 30):
        argv = _ssh_argv(host, key, command)
        try:
            done = subprocess.run(argv, input=stdin, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return 124, "", f"the robot took longer than {timeout:g} seconds for {shlex.quote(command)}"
        except OSError as error:
            return 127, "", f"could not start ssh for the robot: {error}"
        return done.returncode, done.stdout, done.stderr

    return run


def _resolve_key(key: str | None) -> str | None:
    """The ssh key to use: the argument, then ``AGENT_SSH_KEY``, then the usual Reachy Mini key."""
    if key:
        return key
    return os.environ.get("AGENT_SSH_KEY") or os.environ.get("KIT_SSH_KEY") or "~/.ssh/id_reachy_mini"


def _parse_env(text: str) -> dict[str, str]:
    """Read ``KEY=value`` lines and ignore comments and blank lines."""
    values: dict[str, str] = {}
    for line in text.splitlines():
        found = KEY_RE.match(line.strip())
        if found:
            values[found.group(1)] = found.group(2).strip()
    return values


def _read_setting(name: str, raw: str | None):
    """Turn one agent.env value into a number, falling back to the default when it does not fit."""
    spec = SETTINGS[name]
    if raw is None or raw == "":
        return spec.default
    try:
        if spec.kind == "flag":
            value = int(raw)
            if value not in (0, 1):
                return spec.default
            return value
        if spec.kind == "int":
            return int(raw) if spec.low <= int(raw) <= spec.high else spec.default
        number = float(raw)
        return number if spec.low <= number <= spec.high else spec.default
    except ValueError:
        return spec.default


def _read_mode(raw) -> str:
    """The mode a robot reports, with the old word spark read as agent."""
    mode = str(raw or "").strip()
    if mode == "spark":
        return "agent"
    return mode or "stock"


def _modes_from_script(text: str) -> list[str]:
    """Pull the offered modes out of the usage line in the robot's mode script."""
    found: list[str] = []
    for line in text.splitlines():
        at = line.find(USAGE_MARKER)
        if at < 0:
            continue
        tail = line[at + len(USAGE_MARKER) :].split('"', 1)[0]
        for piece in tail.split("|"):
            mode = piece.strip().strip("'\"")
            if mode == "spark":  # the old word for the agent mode
                mode = "agent"
            if mode in MODE_ORDER and mode not in found:
                found.append(mode)
        break
    return [mode for mode in MODE_ORDER if mode in found]


def _format_value(name: str, value) -> str:
    """Write one setting the way agent.env wants it."""
    spec = SETTINGS[name]
    if spec.kind == "float":
        return f"{value:g}"
    return str(int(value))


def _validate(name: str, value):
    """Check one setting before anything touches the robot, and say what to send instead."""
    spec = SETTINGS[name]
    if isinstance(value, bool):
        raise ValueError(
            f"{name} needs a plain number, but got true or false. Send 0 or 1 for {name}."
        )
    if isinstance(value, str):
        text = value.strip()
        if not re.fullmatch(r"[+-]?(\d+(\.\d+)?|\.\d+)", text):
            raise ValueError(
                f"{name} needs a number, but got {value!r}. Send a number like {_example(spec)}."
            )
        value = float(text) if "." in text else int(text)
    if spec.kind == "int":
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(
                f"{name} needs a whole number, but got {value!r}. Send one like {_example(spec)}."
            )
    elif not isinstance(value, (int, float)):
        raise ValueError(
            f"{name} needs a number, but got {value!r}. Send a number like {_example(spec)}."
        )
    if not spec.low <= value <= spec.high:
        raise ValueError(
            f"{name} must sit between {spec.low} and {spec.high}, but got {value}. "
            f"Send a number in that range, like {_example(spec)}."
        )
    if spec.kind == "flag" and int(value) not in (0, 1):
        raise ValueError(
            f"{name} takes only 0 or 1, but got {value}. Send 0 to turn it off or 1 to turn it on."
        )
    return int(value) if spec.kind in ("flag", "int") else float(value)


def _example(spec: Setting) -> str:
    """A sample value for an error message."""
    if spec.kind == "float":
        return f"{spec.default:g}"
    return str(spec.default)


def _rewrite(env_text: str, updates: dict[str, str]) -> str:
    """Swap in the line of each updated key, keep other lines and comments, append new ones."""
    lines = env_text.splitlines()
    pending = dict(updates)
    kept: list[str] = []
    for line in lines:
        found = KEY_RE.match(line.strip())
        if found and found.group(1) in pending:
            name = found.group(1)
            kept.append(f"{name}={pending.pop(name)}")
        else:
            kept.append(line)
    for name, rendered in pending.items():
        kept.append(f"{name}={rendered}")
    return "\n".join(kept) + "\n"


ROOM_TIMEOUT = 5  # seconds: the card asks again soon, so a slow robot is not waited for
STATUS_TTL = 4.0  # seconds one ssh answer is reused


class AgentRobot:
    """Talks to one robot over ssh: what the kit reports now, and how to change it."""

    def __init__(self, host: str, runner=None, key: str | None = None) -> None:
        if not HOST_RE.match(host or ""):
            raise ValueError(
                f"{host!r} is not a usable robot address. Use letters, digits, dots, dashes and "
                "colons, like reachy-mini.local or 192.0.2.10."
            )
        self.host = host
        self.key = _resolve_key(key)
        self._run = runner or _default_runner(host, self.key)
        self._cached: tuple[float, dict] | None = None
        self._health: tuple[float, tuple[list, list]] | None = None

    def _call(self, command: str, stdin: str | None = None) -> tuple[int, str, str]:
        result = self._run(command, stdin)
        return result[0], result[1], result[2]

    def _read_all(self) -> dict:
        """Read agent.env, the mode script and the process list, keeping the raw agent.env text."""
        env_code, env_text, env_err = self._call(READ_ENV)
        script_code, script_text, script_err = self._call(READ_MODE_SCRIPT)
        run_code, run_text, run_err = self._call(CHECK_RUNNING)
        problems = [part for part in (env_err, script_err, run_err) if part.strip()]
        # pgrep answers 1 when nothing matches: the kit is stopped, the robot is fine.
        codes = (env_code, script_code, 0 if run_code == 1 else run_code)
        if any(code != 0 for code in codes):
            detail = (
                problems[0].strip() if problems else f"exit code {next(c for c in codes if c != 0)}"
            )
            return {
                "reachable": False,
                "mode": "",
                "running": False,
                "modes": [],
                "settings": {name: spec.default for name, spec in SETTINGS.items()},
                "error": (
                    f"The robot refused the dashboard's ssh login ({detail}). Start the dashboard with "
                    "AGENT_SSH_KEY set to the robot's key file (docs/dev/agent/setup.md), then reload."
                    if "permission denied" in detail.lower()
                    else f"The robot did not answer over ssh ({detail}). Check that {self.host} is on "
                    "the network and powered, then try again."
                ),
                "env_text": "",
            }
        values = _parse_env(env_text)
        return {
            "reachable": True,
            "mode": _read_mode(values.get("AGENT_BRAIN_MODE")),
            "running": bool(run_text.strip()),
            "modes": _modes_from_script(script_text),
            "old_word": "|spark" in script_text,
            "settings": {
                name: _read_setting(name, values.get(name)) for name, spec in SETTINGS.items()
            },
            "error": "",
            "env_text": env_text,
        }

    def health(self) -> tuple[list, list]:
        """Read-only checks and recent log errors from the robot, for the shared Health page."""
        now = time.monotonic()
        if self._health and now - self._health[0] < HEALTH_TTL:
            return self._health[1]
        code, out, _err = self._run(HEALTH_SCRIPT)
        if code != 0 and "::temp" not in out:
            result: tuple[list, list] = (
                [{"name": "Robot", "state": "failed", "message": "The robot did not answer.", "advice": "Check that it is on and on the same network."}],
                [],
            )
        else:
            result = linux_health.parse(out)
        self._health = (now, result)
        return result

    def room(self) -> tuple[float, dict] | None:
        """``(robot time, held value)`` for the room card, or None when the robot holds nothing or did not answer."""
        code, out, _err = self._run(READ_ROOM, timeout=ROOM_TIMEOUT)
        clock, _, text = out.partition("\n")
        try:
            held = json.loads(text)
            return (float(clock), held) if code == 0 and isinstance(held, dict) else None
        except ValueError:
            return None

    def status(self) -> dict:
        """Everything the page shows: whether the robot answers, its mode, and its settings.

        Several rows on one page ask for it, so an answer is reused for ``STATUS_TTL`` seconds (a write drops it)."""
        now = time.monotonic()
        if self._cached and now - self._cached[0] < STATUS_TTL:
            return dict(self._cached[1])
        snapshot = self._read_all()
        snapshot.pop("env_text", None)
        self._cached = (now, snapshot)
        return dict(snapshot)

    def save_settings(self, changes: dict) -> dict:
        """Validate the changes, rewrite agent.env, then run the scripts that make them stick."""
        self._cached = None
        if not changes:
            return {
                "ok": False,
                "message": (
                    'Nothing to save. Send at least one setting, for example {"AGENT_VOLUME": 80}.'
                ),
            }
        unknown = [name for name in changes if name not in SETTINGS]
        if unknown:
            known = ", ".join(sorted(SETTINGS))
            return {
                "ok": False,
                "message": (
                    f"{', '.join(unknown)} is not a kit setting. Use one of these instead: {known}."
                ),
            }
        try:
            checked = {name: _validate(name, value) for name, value in changes.items()}
        except ValueError as error:
            return {"ok": False, "message": str(error)}

        snapshot = self._read_all()
        if not snapshot["reachable"]:
            # Writing now would replace agent.env with only the new lines.
            return {"ok": False, "message": snapshot["error"] + " Nothing was changed."}
        updates = {name: _format_value(name, value) for name, value in checked.items()}
        code, _, err = self._call(WRITE_ENV, _rewrite(snapshot["env_text"], updates))
        if code != 0:
            detail = err.strip() or f"exit code {code}"
            return {
                "ok": False,
                "message": (
                    f"Writing agent.env on {self.host} failed ({detail}). Check the ssh key and the "
                    "free space on the robot, then save again."
                ),
            }
        notes = [f"Saved {len(checked)} setting(s) on {self.host}."]
        if "AGENT_SILENT_START" in checked:
            code, _, err = self._call(SILENT_START)
            notes.append(
                "silent-start ran"
                if code == 0
                else f"silent-start did not run cleanly ({err.strip() or code})"
            )
        if snapshot["mode"] != "stock":
            code, _, err = self._call(RESTART_KIT)
            notes.append(
                "the kit restarted"
                if code == 0
                else f"the kit restart reported trouble ({err.strip() or code})"
            )
        else:
            notes.append("the kit is in stock mode, so it was left alone")
        return {"ok": True, "message": "; ".join(notes) + "."}

    def set_mode(self, mode: str) -> dict:
        """Switch the brain mode, using only the modes the robot's own script offers."""
        self._cached = None
        snapshot = self._read_all()
        offered = snapshot["modes"]
        if not offered:
            return {
                "ok": False,
                "message": (
                    f"The robot did not tell us which modes it offers "
                    f"({snapshot['error'] or 'no usage line'}). Check the ssh connection and the "
                    "brain-mode.sh script, then try again."
                ),
            }
        if mode not in offered:
            return {
                "ok": False,
                "message": (
                    f"{mode!r} is not a mode this robot offers. Pick one of: {', '.join(offered)}."
                ),
            }
        word = "spark" if mode == "agent" and snapshot["old_word"] else mode
        code, _, err = self._call(f"~/maipai-agent/brain-mode.sh {word}")
        if code != 0:
            detail = err.strip() or f"exit code {code}"
            return {
                "ok": False,
                "message": (
                    f"Switching to {mode} failed ({detail}). Fix the cause on the robot, then "
                    "switch again."
                ),
            }
        return {"ok": True, "message": f"The kit is now in {mode} mode."}


class FakeAgentRobot:
    """The same three methods with nothing behind them, for ``--fake`` runs."""

    def __init__(self) -> None:
        self.mode = "agent"
        self.running = True
        self.modes = list(MODE_ORDER)
        self.settings = {name: spec.default for name, spec in SETTINGS.items()}

    def room(self) -> None:
        return None

    def status(self) -> dict:
        return {
            "reachable": True,
            "mode": self.mode,
            "running": self.running,
            "modes": list(self.modes),
            "settings": dict(self.settings),
            "error": "",
        }

    def save_settings(self, changes: dict) -> dict:
        if not changes:
            return {
                "ok": False,
                "message": (
                    'Nothing to save. Send at least one setting, for example {"AGENT_VOLUME": 80}.'
                ),
            }
        unknown = [name for name in changes if name not in SETTINGS]
        if unknown:
            known = ", ".join(sorted(SETTINGS))
            return {
                "ok": False,
                "message": (
                    f"{', '.join(unknown)} is not a kit setting. Use one of these instead: {known}."
                ),
            }
        try:
            checked = {name: _validate(name, value) for name, value in changes.items()}
        except ValueError as error:
            return {"ok": False, "message": str(error)}
        touched_silent = "AGENT_SILENT_START" in checked
        self.settings.update({name: value for name, value in checked.items()})
        notes = [f"Saved {len(checked)} setting(s) in memory."]
        if touched_silent:
            notes.append("silent-start ran")
        notes.append(
            "the kit restarted"
            if self.mode != "stock"
            else "the kit is in stock mode, so it was left alone"
        )
        return {"ok": True, "message": "; ".join(notes) + "."}

    def set_mode(self, mode: str) -> dict:
        if mode not in self.modes:
            return {
                "ok": False,
                "message": (
                    f"{mode!r} is not a mode this robot offers. Pick one of: "
                    f"{', '.join(self.modes)}."
                ),
            }
        self.mode = mode
        return {"ok": True, "message": f"The kit is now in {mode} mode."}
