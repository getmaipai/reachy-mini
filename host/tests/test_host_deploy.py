"""scripts/host-deploy.sh keeps the release before and rolls back (offline: the build step is stubbed)."""
import os
import pathlib
import shutil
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


def _git(cwd, *args):
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=cwd)


def test_plan_sc3_dirty_tree_rebuilds(tmp_path):
    """A dirty host release directory is reused, so the build must still run on every deploy."""
    repo = tmp_path / "repo"
    repo.mkdir(parents=True)
    shutil.copytree(ROOT / "scripts", repo / "scripts")
    shutil.copytree(ROOT / "host", repo / "host")
    for args in (("init", "-q"), ("config", "user.email", "sage@example.com"),
                 ("config", "user.name", "sage")):
        assert _git(repo, *args).returncode == 0

    def build(marker):
        return (
            f'echo "{marker}" > "$RELEASE_DIR/BUILD_MARKER"; '
            'printf "commit=%s\\nat=%s\\n" "$COMMIT" "$DIRTY" > "$RELEASE_DIR/DEPLOYED"'
        ) + " # " + marker

    env = dict(os.environ, MAIPAI_HOST_HOME=str(tmp_path / "home"))
    (repo / "host" / "notes.txt").write_text("one\n")
    assert _git(repo, "add", "-A").returncode == 0
    assert _git(repo, "commit", "-qm", "first").returncode == 0
    first = subprocess.run(
        ["bash", str(repo / "scripts/host-deploy.sh"), "host"],
        capture_output=True, text=True, cwd=repo,
        env=dict(env, HOST_DEPLOY_BUILD=build("first")))
    assert first.returncode == 0, first.stdout + first.stderr
    releases = list((tmp_path / "home" / "releases").iterdir())
    assert len(releases) == 1 and not releases[0].name.endswith("-dirty")
    first_release_name = releases[0].name
    assert (releases[0] / "BUILD_MARKER").read_text().strip() == "first"

    # same commit, now dirty: the release directory is reused, so the build has to run again
    def deploy(marker):
        return subprocess.run(
            ["bash", str(repo / "scripts/host-deploy.sh"), "host"],
            capture_output=True, text=True, cwd=repo,
            env=dict(env, HOST_DEPLOY_BUILD=build(marker)))

    (repo / "host" / "notes.txt").write_text("two\n")
    second = deploy("second")
    assert second.returncode == 0, second.stdout + second.stderr
    dirty = tmp_path / "home" / "releases" / f"{first_release_name}-dirty"
    assert dirty.is_dir()
    assert (dirty / "BUILD_MARKER").read_text().strip() == "second"
    assert (dirty / "DEPLOYED").read_text().splitlines()[0].endswith("-dirty")

    # still dirty at the same commit: the directory already exists, yet the build must not be skipped
    (repo / "host" / "notes.txt").write_text("three\n")
    third = deploy("third")
    assert third.returncode == 0, third.stdout + third.stderr
    assert sorted(p.name for p in (tmp_path / "home" / "releases").iterdir()) == [
        first_release_name, f"{first_release_name}-dirty"]
    assert (dirty / "BUILD_MARKER").read_text().strip() == "third"
