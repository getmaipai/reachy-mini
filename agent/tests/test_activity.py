"""Auto-sleep is honest: every live-talk journal line (user, assistant, audio, barge-in, tool calls) restarts the quiet clock, so the robot never sleeps mid-talk."""
import agent_service

NOT_TALK = {"ready", "pipeline", "session", "sleepmove", "appstop", "appstart", "antenna", "motor"}   # start-up, sleep and fault signals, not talk


def test_every_talk_kind_counts_as_activity():
    kinds = {kind for _, kind in agent_service.JOURNAL_PATTERNS}
    assert kinds - NOT_TALK <= agent_service.TALK_KINDS
    assert not (NOT_TALK & agent_service.TALK_KINDS)


def test_a_line_from_each_talk_kind_parses_to_a_talk_kind():
    lines = ["Tool call: play_emotion emotion=happy1", "role=assistant content=hello", "Turn latency: first audio delta 0.4",
             "User intervention: flushing", "role=user content=hi", "Tool call: camera"]
    for line in lines:
        kind, _ = agent_service.parse_journal_line(line)
        assert kind in agent_service.TALK_KINDS, line
