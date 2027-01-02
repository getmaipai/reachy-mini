"""The kit writes whether a conversation is open to a file a deploy can read, and a quiet check is not a conversation."""
import time

import agent_service
from test_soft_word_keeps_hearing import quiet_open


def test_the_file_says_open_for_a_real_conversation_and_closed_for_a_quiet_check(monkeypatch, tmp_path):
    state = tmp_path / "conversation.state"
    monkeypatch.setattr(agent_service, "CONVERSATION_STATE", str(state))
    comp, _, _ = quiet_open(monkeypatch)                 # home.active, no quiet window: a real conversation
    comp.note_conversation()
    assert state.read_text().startswith("open=1 at=")
    comp.soft_until = time.monotonic() + 5                # a quiet check: Home has not said the words were for the robot
    comp.note_conversation()
    assert state.read_text().startswith("open=0 at=")
    comp.soft_until = 0.0
    comp.home.active = False
    before = state.read_text()
    comp.note_conversation()
    assert state.read_text() == before                    # still closed: the time it closed is kept


def test_audio_counts_are_told_once_a_minute():
    import home_client
    count = home_client.AudioCount(now=100.0)
    for i in range(50):
        assert count.block(silenced=i < 20, now=100.0 + i * 0.02) is None
    line = count.block(silenced=False, now=160.5)
    assert "51 blocks" in line and "20 sent as silence" in line
    assert count.block(silenced=False, now=161.0) is None  # a new minute started
