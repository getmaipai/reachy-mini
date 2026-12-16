"""scripts/host-deploy.sh keeps the release before and rolls back (offline: the build step is stubbed)."""
import os
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]


def run(base, *args, build="true"):
    env = dict(os.environ, MAIPAI_HOST_HOME=str(base), HOST_DEPLOY_BUILD=build)
    return subprocess.run(["bash", str(ROOT / "scripts/host-deploy.sh"), *args], capture_output=True, text=True, cwd=ROOT, env=env)


def test_deploy_then_rollback(tmp_path):
    assert run(tmp_path, "host").returncode == 0
    first = (tmp_path / "current").resolve()
    assert (first / "DEPLOYED").exists()
    # a second release: a fake commit directory, switched in by the same code path
    second = tmp_path / "releases" / "fake2"
    second.mkdir()
    os.symlink(first, tmp_path / "previous")
    os.replace(tmp_path / "current", tmp_path / "current.old")
    os.symlink(second, tmp_path / "current")
    assert run(tmp_path, "--rollback").returncode == 0
    assert (tmp_path / "current").resolve() == first
    assert (tmp_path / "previous").resolve() == second


def test_rollback_without_previous_says_what_to_do(tmp_path):
    r = run(tmp_path, "--rollback")
    assert r.returncode != 0 and "host-deploy.sh host" in r.stdout


def test_failed_build_leaves_no_release(tmp_path):
    r = run(tmp_path, "host", build="exit 1")
    assert r.returncode != 0
    assert not list((tmp_path / "releases").glob("*"))


def test_a_release_holding_stale_code_is_refused_and_deleted(tmp_path):
    """uv reused a cached wheel once and shipped old code under a new commit name (dashboard-feed-stall.md, round 3)."""
    stale = (
        'S="$RELEASE_DIR/venv/lib/python3.13/site-packages"; mkdir -p "$S"; '
        f'cp -R "{ROOT}/host/maipai_body" "$S/maipai_body"; '
        'echo "# old code" >> "$S/maipai_body/bodies/reachy_mini/client.py"'
    )
    r = run(tmp_path, "host", build=stale)
    assert r.returncode == 1
    assert "stale build cache" in r.stdout
    assert not list((tmp_path / "releases").glob("*"))


def test_a_release_with_matching_code_is_accepted(tmp_path):
    fresh = (
        'S="$RELEASE_DIR/venv/lib/python3.13/site-packages"; mkdir -p "$S"; '
        f'cp -R "{ROOT}/host/maipai_body" "$S/maipai_body"'
    )
    assert run(tmp_path, "host", build=fresh).returncode == 0
