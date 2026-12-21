"""The words Home heard and the reply are kept on the robot, short and only until it restarts."""
import agent_service


def test_what_was_heard_and_said_is_recorded(tmp_path):
    path = str(tmp_path / "turns.log")
    agent_service.note_turn("USER", "what time is it", path=path)
    agent_service.note_turn("ASSISTANT", "Half past four.", path=path)
    lines = open(path).read().splitlines()
    assert lines[0].endswith(" heard: what time is it")
    assert lines[1].endswith(" said: Half past four.")


def test_the_record_stays_short(tmp_path):
    path = str(tmp_path / "turns.log")
    for n in range(agent_service.TURNS_KEPT + 25):
        agent_service.note_turn("USER", f"line {n}", path=path)
    lines = open(path).read().splitlines()
    assert len(lines) == agent_service.TURNS_KEPT
    assert lines[-1].endswith(f"line {agent_service.TURNS_KEPT + 24}")


def test_a_full_disk_never_stops_the_conversation(tmp_path):
    agent_service.note_turn("USER", "hello", path=str(tmp_path / "no" / "such" / "turns.log"))
