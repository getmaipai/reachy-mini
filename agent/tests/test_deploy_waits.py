"""A deploy never cuts a conversation and never runs beside another deploy. On 2027-01-02 a second session deployed and restarted the
agent 12 s after the owner's command, and his next line went to a robot that was restarting."""
import time

from test_deploy import deploy, make_src


def kit_dir(home):
    kit = home / "maipai-agent"
    kit.mkdir(parents=True, exist_ok=True)
    return kit


def test_a_deploy_waits_while_a_conversation_is_open_and_sends_nothing(tmp_path):
    home = tmp_path / "home"; home.mkdir()
    (kit_dir(home) / "conversation.state").write_text(f"open=1 at={int(time.time())}\n")
    r = deploy(home, make_src(tmp_path), AGENT_DEPLOY_WAIT_S="0")
    assert r.returncode != 0 and "conversation" in (r.stdout + r.stderr)
    assert not (home / "maipai-agent" / "DEPLOYED").exists()


def test_a_deploy_waits_two_minutes_after_the_conversation_closed(tmp_path):
    home = tmp_path / "home"; home.mkdir()
    state = kit_dir(home) / "conversation.state"
    state.write_text(f"open=0 at={int(time.time()) - 10}\n")
    assert deploy(home, make_src(tmp_path), AGENT_DEPLOY_WAIT_S="0").returncode != 0
    state.write_text(f"open=0 at={int(time.time()) - 200}\n")
    r = deploy(home, make_src(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    assert (home / "maipai-agent" / "DEPLOYED").exists()


def test_force_deploys_through_an_open_conversation(tmp_path):
    home = tmp_path / "home"; home.mkdir()
    (kit_dir(home) / "conversation.state").write_text(f"open=1 at={int(time.time())}\n")
    assert deploy(home, make_src(tmp_path), AGENT_DEPLOY_FORCE="1").returncode == 0


def test_a_second_deploy_is_refused_while_one_runs_and_the_lock_is_released_after(tmp_path):
    home = tmp_path / "home"; home.mkdir()
    lock = kit_dir(home) / ".deploy.lock"
    lock.mkdir()
    (lock / "owner").write_text("another-computer 123\n")
    r = deploy(home, make_src(tmp_path))
    assert r.returncode != 0 and "another deploy" in (r.stdout + r.stderr)
    assert not (home / "maipai-agent" / "DEPLOYED").exists()
    (lock / "owner").unlink(); lock.rmdir()
    assert deploy(home, make_src(tmp_path)).returncode == 0
    assert not lock.exists()
