"""One definition of the helpers that were copied around the kit and its scripts."""
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_the_ssh_setup_is_written_once():
    setup = re.compile(r'^\s*\[ -f "\$KEY" \] && SSH\+=\(-i', re.M)
    holders = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "scripts").rglob("*.sh")) if setup.search(p.read_text())]
    assert holders == ["scripts/lib/ssh.sh"]


def test_the_setup_uses_the_key_only_when_it_exists(tmp_path):
    key = tmp_path / "key"
    code = '. scripts/lib/ssh.sh; robot_ssh 7; printf "%s\\n" "${SSH[*]}"'
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "AGENT_SSH_KEY": str(key)}

    def run():
        return subprocess.run(["bash", "-euc", code], cwd=ROOT, env=env, capture_output=True, text=True, check=True).stdout.strip()

    assert run() == "ssh -o ConnectTimeout=7 -o BatchMode=yes"
    key.write_text("x")
    assert run() == f"ssh -o ConnectTimeout=7 -o BatchMode=yes -i {key} -o IdentitiesOnly=yes"


def test_the_agent_reads_numbers_from_the_environment_one_way():
    own = [p.name for p in sorted((ROOT / "agent").glob("*.py")) if re.search(r"^def _setting\(name, default", p.read_text(), re.M)]
    assert own == []
