"""scripts/robot-drift.sh: every kit file install.sh copies to the robot must sit on its list, so drift never hides a module."""
import pathlib
import re

REPO = pathlib.Path(__file__).resolve().parents[2]
DRIFT = REPO / "scripts" / "robot-drift.sh"
INSTALL = REPO / "agent" / "install.sh"
AGENT = REPO / "agent"


def loops():
    """Every `for f in ...; do` line of robot-drift.sh, in order."""
    return [line for line in DRIFT.read_text().splitlines() if line.startswith("for f in ")]


def hand_list():
    """The names in the second loop of robot-drift.sh, the one that walks the top level of agent/."""
    found = loops()
    assert len(found) >= 2, "robot-drift.sh lost its per-file loop: it needs the system glob loop and the agent list loop"
    return found[1].split("for f in ", 1)[1].rsplit("; do", 1)[0].split()


def deployed_files():
    """Top-level files under agent/ that install.sh copies to the robot, read from its scp lines."""
    names = set(re.findall(r"\$HERE/([A-Za-z0-9_.\-]+)", INSTALL.read_text()))
    return sorted(name for name in names if (AGENT / name).is_file())


def test_plan_sc2_list_covers_every_deployed_file():
    listed = hand_list()
    missing = [name for name in deployed_files() if name not in listed]
    assert not missing, "robot-drift.sh never checks these deployed files: " + ", ".join(missing)


def test_plan_sc2_list_names_only_files_that_exist():
    stale = [name for name in hand_list() if not (AGENT / name).exists()]
    assert not stale, "robot-drift.sh lists paths agent/ no longer holds: " + ", ".join(stale)


def test_plan_sc2_system_glob_covers_the_system_scripts():
    first = loops()[0]
    assert "system/*.sh" in first and "system/*.nft" in first, "the first loop of robot-drift.sh must glob agent/system for shell and nft files"
    present = sorted(p.name for p in (AGENT / "system").iterdir() if p.suffix in (".sh", ".nft"))
    assert present, "agent/system holds no shell or nft files, so the glob in robot-drift.sh checks nothing"


if __name__ == "__main__":
    import sys

    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok   " + name)
            except AssertionError as exc:
                failed = 1
                print("FAIL " + name + ": " + str(exc))
    sys.exit(failed)