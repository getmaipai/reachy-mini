"""Write one proof result line (see the daily plan, "Proof result line")."""
import datetime
import os
import subprocess
import sys


def line(verdict, mode, slice_no, brain, target, measured, want):
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip() or "none"
    at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    vals = " ".join("%s=%s" % kv for kv in measured)
    return "%s %s slice=%s brain=%s target=%s sha=%s at=%s %s want=%s" % (
        verdict, mode, slice_no, brain, target, sha, at, vals, ",".join(want))


def record(text, mode, runs_dir=".runs"):
    os.makedirs(runs_dir, exist_ok=True)
    with open(os.path.join(runs_dir, "verify-%s.result" % mode), "w") as f:
        f.write(text + "\n")
    with open(os.path.join(runs_dir, "proofs.tsv"), "a") as f:
        f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    print(__doc__)
    sys.exit(2)
