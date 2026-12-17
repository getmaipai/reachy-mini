"""After the folder move the root helper still only reads files named in ~/maipai-kit, so the hooks must pass that name."""
import pathlib
import subprocess

SYSTEM = pathlib.Path(__file__).resolve().parents[1] / "system"


def rule_paths(hook, home, kit):
    lines = []
    for line in (SYSTEM / hook).read_text().splitlines():
        if line.startswith(("KIT=", "HKIT=", "RULES=", "OFF=")) or line.startswith('[ -L "$HOME/maipai-kit"'):
            lines.append(line)
    lines.append('printf "%s\\n" "$RULES" "${OFF:-}"')
    return subprocess.run(["bash", "-c", "\n".join(lines)], capture_output=True, text=True,
                          env={"HOME": str(home), "KIT": str(kit), "PATH": "/usr/bin:/bin"}).stdout.split()


def test_moved_folder_is_named_by_the_link(tmp_path):
    new = tmp_path / "maipai-agent"
    new.mkdir()
    (tmp_path / "maipai-kit").symlink_to("maipai-agent")
    for hook in ("20-ports.sh", "50-egress.sh"):
        paths = rule_paths(hook, tmp_path, new)
        assert paths and all(p.startswith(str(tmp_path / "maipai-kit") + "/") for p in paths), (hook, paths)


def test_a_folder_that_was_never_moved_keeps_its_own_name(tmp_path):
    new = tmp_path / "maipai-agent"
    new.mkdir()
    for hook in ("20-ports.sh", "50-egress.sh"):
        paths = rule_paths(hook, tmp_path, new)
        assert paths and all(p.startswith(str(new) + "/") for p in paths), (hook, paths)
