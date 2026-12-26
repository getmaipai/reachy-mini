#!/usr/bin/env python3
"""Read the Reachy's logs over SSH and mark each behavior of the ten illusion scenes fired or not.

Intent: the watched proof. A person acts out the scenes in docs/user/agent/illusion-scenes.md, then this prints one line
per expected behavior: FIRED, REFUSED (with the logged reason), NOT SEEN, or NO LOG LINE YET.
Usage: python3 scripts/robot/illusion_check.py --since "2026-12-25 09:30" [--until T] [--hours N]
       [--host pollen@reachy-mini.local] [--key PATH] [--agent-log FILE --home-log FILE --now "YYYY-MM-DD HH:MM:SS"]
Times are the robot's own clock. Read only: it runs `cat` and `date` on the robot, writes nothing there, and never prints
a log line, only counts and fixed reasons (spoken words never reach these logs, and none is printed).
Placement: Reachy-specific patterns live here; the scene list is in illusion_scenes.py (moves to commons bot-host).
"""
import argparse
import datetime
import os
import re
import statistics
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import illusion_scenes  # noqa: E402

DEFAULT_HOST = "pollen@reachy-mini.local"
# The same key rule as scripts/status-push.sh: REACHY_SSH_KEY names another key file on a machine that has one.
DEFAULT_KEY = os.environ.get("REACHY_SSH_KEY") or os.path.expanduser("~/.ssh/id_reachy_mini")
FIRED, REFUSED, NOT_SEEN, NO_LINE = "FIRED", "REFUSED", "NOT SEEN", "NO LOG LINE YET"
HOME_SIDE = "Home decides this and the robot logs no line for it; judge it by ear"

# Behavior id -> evidence. Patterns are (log, regex). "fired" means it happened; "refused" means it was tried and held
# back (a named group "reason" gives the logged reason); "tried" is only counted; "pending" names the session that
# will add a line. kind "calm": FIRED when "evidence" is seen and no "refused" (problem) line is.
EVIDENCE = {
    "turns_to_person": {"fired": [("home", r"move: face lock head")]},
    "greets": {"pending": "hum-greeting adds a greeting line; hum-sound names the cue"},
    "smiles_back": {"pending": "hum-greeting adds the smile default; hum-sound names the cue"},
    "sound_glance": {
        "fired": [("home", r"move: sound head")],
        "tried": [("home", r"cue: sound started")],
        "refused": [("home", r"move: sound refused \((?P<reason>[^)]*)\)"),
                    ("home", r"sound: loud but no glance, (?P<reason>.*)"),
                    ("home", r"sound: loud but (?P<reason>the sound card gave no bearing)"),
                    ("home", r"cue: sound skipped \((?P<reason>[^)]*)\)")]},
    "shared_look": {
        "pending": "hum-shared-look adds a shared look line",
        "refused": [("home", r"shared look picture not sent: (?P<reason>\w+)")]},
    "name_answers": {"fired": [("agent", r"heard its name \("), ("home", r"pose: listening on \(woke by wake_word")]},
    "name_ignores": {"fired": [("agent", r"the words were not for the robot")], "pending": HOME_SIDE},
    "cut_in_stops": {"pending": HOME_SIDE},
    "cut_in_picks_up": {"pending": HOME_SIDE},
    "waits_in_pause": {"pending": HOME_SIDE},
    "tease_answers": {"fired": [("home", r"turn clock: waited .* answered\)")]},
    "tease_in_character": {"pending": HOME_SIDE},
    "stays_quiet": {
        "kind": "calm",
        "evidence": [("home", r"turn: sending target|move: voice (clear )?head")],
        "refused": [("home", r"(?P<reason>turn clock: waited) .* answered\)"),
                    ("home", r"pose: (?P<reason>listening on) \(woke by")]},
    "idle_life": {"fired": [("home", r"move: cue head")]},
    "not_frozen": {
        "kind": "calm",
        "evidence": [("agent", r"link gateway=")],
        "refused": [("agent", r"(?P<reason>awake but not moving) for"), ("agent", r"(?P<reason>CRASH), restarting")]},
    "says_away": {"fired": [("agent", r"MaiPai Home is away: saying")]},
    "local_commands": {"fired": [("agent", r"local command: "), ("agent", r"MaiPai Home is away: local commands")]},
    "reconnects": {
        "fired": [("agent", r"Home is back")],
        "tried": [("agent", r"lost Home: staying up and reconnecting")],
        "refused": [("agent", r"(?P<reason>Home did not come back): going to sleep")]},
}

WAKE_PATTERNS = {
    "microphone open": re.compile(r"microphone open (\d+) ms after the wake"),
    "ready to talk": re.compile(r"ready to talk \(Home hears you (\d+) ms after the wake\)"),
}
_COMPILED = {}


def compile_evidence():
    """Compile every pattern once."""
    if _COMPILED:
        return
    for bid, spec in EVIDENCE.items():
        for key in ("fired", "tried", "refused", "evidence"):
            _COMPILED[(bid, key)] = [(log, re.compile(rx)) for log, rx in spec.get(key, [])]


def parse_time(text):
    """A robot-local time from "YYYY-MM-DD HH:MM[:SS]"."""
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.datetime.strptime(text.strip(), fmt)
        except ValueError:
            continue
    raise ValueError(f"cannot read the time '{text}'. Use YYYY-MM-DD HH:MM, in the robot's own clock.")


def decode(raw):
    """Log text from bytes; binary bytes (the eyes board writes some) become replacement marks, never an error."""
    return raw.decode("utf-8", errors="replace").replace("\x00", "")


AGENT_STAMP = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) ")
HOME_STAMP = re.compile(r"^(\d\d):(\d\d):(\d\d) ")


def stamp_agent(lines):
    """(time, text) per line. agent.log lines carry the date; a line without one takes the line before it."""
    out, last = [], None
    for line in lines:
        m = AGENT_STAMP.match(line)
        if m:
            last = datetime.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S")
            line = line[m.end():]
        out.append((last, line))
    return [(t, x) for t, x in out if t is not None]


def stamp_home(lines, now):
    """(time, text) per line. home.log lines carry only HH:MM:SS, many none. The file ends at `now`: walk back from there,
    stepping a day each time the clock jumps up, and let an unstamped line take the stamp of the line before it."""
    parsed = []
    for line in lines:
        m = HOME_STAMP.match(line)
        parsed.append((datetime.time(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None,
                       line[m.end():] if m else line))
    times = [None] * len(parsed)
    later = now
    for i in range(len(parsed) - 1, -1, -1):
        tod = parsed[i][0]
        if tod is None:
            continue
        candidate = datetime.datetime.combine(later.date(), tod)
        while candidate > later:
            candidate -= datetime.timedelta(days=1)
        times[i] = later = candidate
    out, last = [], None
    first = next((t for t in times if t is not None), None)
    for i, (_, text) in enumerate(parsed):
        last = times[i] or last or first
        if last is not None:
            out.append((last, text))
    return out


def normalize(reason):
    """A reason without its numbers, so equal reasons count together."""
    return re.sub(r"\d+(\.\d+)?", "N", reason.strip())[:70]


def judge(bid, logs, since, until):
    """The result for one behavior: (status, detail string)."""
    spec = EVIDENCE[bid]
    counts = {}
    reasons = {}
    for key in ("fired", "tried", "refused", "evidence"):
        total = 0
        for log, rx in _COMPILED[(bid, key)]:
            for when, text in logs[log]:
                if since <= when <= until:
                    m = rx.search(text)
                    if m:
                        total += 1
                        if key == "refused":
                            reason = normalize(m.groupdict().get("reason") or m.group(0))
                            reasons[reason] = reasons.get(reason, 0) + 1
        counts[key] = total
    tried = f", tried {counts['tried']}" if counts["tried"] else ""
    if spec.get("kind") == "calm":
        if reasons:
            return REFUSED, ", ".join(f"{r} x{n}" for r, n in sorted(reasons.items(), key=lambda kv: -kv[1])[:5])
        if counts["evidence"]:
            return FIRED, "quiet, no problem line while the log was alive"
        return NOT_SEEN, "no sign anyone was heard in this window"
    if counts["fired"]:
        return FIRED, f"x{counts['fired']}{tried}"
    if reasons:
        top = ", ".join(f"{r} x{n}" for r, n in sorted(reasons.items(), key=lambda kv: -kv[1])[:5])
        return REFUSED, f"{top}{tried}"
    if spec.get("pending"):
        return NO_LINE, f"{spec['pending']}{tried}"
    return NOT_SEEN, f"no matching line{tried}"


def wake_times(logs, since, until):
    """Per wake pattern: (count, median ms, slowest ms) from agent.log lines in the window."""
    out = {}
    for name, rx in WAKE_PATTERNS.items():
        values = [int(m.group(1)) for when, text in logs["agent"] if since <= when <= until
                  for m in [rx.search(text)] if m]
        out[name] = (len(values), statistics.median(values) if values else None, max(values) if values else None)
    return out


def report(logs, since, until):
    """The printable report, one string per line."""
    compile_evidence()
    lines = [f"illusion check, robot clock {since:%Y-%m-%d %H:%M} to {until:%Y-%m-%d %H:%M}"]
    tally = {FIRED: 0, REFUSED: 0, NOT_SEEN: 0, NO_LINE: 0}
    for scene in illusion_scenes.SCENES:
        lines.append(f"Scene {scene['id']}: {scene['title']}")
        for bid, label in scene["expect"]:
            status, detail = judge(bid, logs, since, until)
            tally[status] += 1
            lines.append(f"  {status:<15} {label}: {detail}")
    lines.append("Wake to ready")
    for name, (count, median, slowest) in wake_times(logs, since, until).items():
        lines.append(f"  {name}: " + (f"{count} wakes, median {median:.0f} ms, slowest {slowest} ms" if count else "no wake in this window"))
    lines.append("Totals: " + ", ".join(f"{n} {s}" for s, n in tally.items()))
    return lines


PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "user", "agent", "illusion-scenes.md")


def lint_scenes(page):
    """Problems (a list of sentences) when the scenes page lacks a scene title or its sentence; empty when it is complete."""
    with open(page, encoding="utf-8") as f:
        text = f.read()
    problems = []
    for scene in illusion_scenes.SCENES:
        if f"**{scene['title']}.**" not in text:
            problems.append(f"the scenes page has no scene named '{scene['title']}'. Add it to {os.path.basename(page)}.")
    return problems


def ssh_read(host, key, command):
    """stdout bytes of one read-only command on the robot."""
    argv = ["ssh", "-i", key, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", host, command]
    result = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"ssh to {host} failed ({decode(result.stderr).strip()[:120]}). "
                           "Check the robot is on and the key is allowed, then run it again.")
    return result.stdout


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--since", help="start, robot clock, YYYY-MM-DD HH:MM")
    ap.add_argument("--until", help="end, robot clock; default now")
    ap.add_argument("--hours", type=float, help="the last N hours instead of --since")
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--key", default=DEFAULT_KEY)
    ap.add_argument("--agent-log", help="read this local file instead of the robot")
    ap.add_argument("--home-log", help="read this local file instead of the robot")
    ap.add_argument("--lint-scenes", action="store_true", help="check the scenes page lists all ten scenes; exit 1 if not")
    ap.add_argument("--page", default=PAGE, help="the scenes page for --lint-scenes")
    ap.add_argument("--now", help="the robot clock now, with --agent-log and --home-log")
    args = ap.parse_args(argv)
    if args.lint_scenes:
        try:
            problems = lint_scenes(args.page)
        except OSError as exc:
            problems = [f"cannot read the scenes page ({exc}). Check the path."]
        print("\n".join(problems) if problems else f"illusion scenes page: all {len(illusion_scenes.SCENES)} scenes listed")
        return 1 if problems else 0
    try:
        if args.agent_log and args.home_log:
            now = parse_time(args.now) if args.now else datetime.datetime.now()
            with open(args.agent_log, "rb") as f:
                raw_agent = f.read()
            with open(args.home_log, "rb") as f:
                raw_home = f.read()
        else:
            now = parse_time(decode(ssh_read(args.host, args.key, "date '+%Y-%m-%d %H:%M:%S'")))
            raw_agent = ssh_read(args.host, args.key, "cat ~/maipai-agent/agent.log")
            raw_home = ssh_read(args.host, args.key, "cat ~/maipai-agent/home.log")
        until = parse_time(args.until) if args.until else now
        if args.hours is not None:
            since = until - datetime.timedelta(hours=args.hours)
        elif args.since:
            since = parse_time(args.since)
        else:
            ap.error("give --since 'YYYY-MM-DD HH:MM' or --hours N")
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"illusion check: {exc}")
        return 2
    logs = {"agent": stamp_agent(decode(raw_agent).splitlines()),
            "home": stamp_home(decode(raw_home).splitlines(), now)}
    print("\n".join(report(logs, since, until)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
