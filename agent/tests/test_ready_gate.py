"""The ready cue comes from the chat session being up, not from the app's 5 second latency log."""
import agent_service


def test_journal_lines_for_the_pipeline_and_the_session_are_recognized():
    pipeline = "INFO reachy_mini.media.audio_gstreamer:645 | Head wobbler enabled"
    session = "INFO reachy_mini_conversation_app.huggingface_realtime:1262 | Realtime session updated successfully"
    assert agent_service.parse_journal_line(pipeline)[0] == "pipeline"
    assert agent_service.parse_journal_line(session)[0] == "session"


def test_ready_is_the_session_coming_up_after_the_audio_pipeline_started():
    gate = agent_service.ReadyGate(clock=lambda: 0.0)
    assert gate.note("appstart") is False
    assert gate.note("pipeline") is False
    assert gate.note("session") is True


def test_the_late_latency_line_does_not_announce_ready_twice():
    gate = agent_service.ReadyGate(clock=lambda: 0.0)
    for kind in ("appstart", "pipeline", "session"):
        gate.note(kind)
    assert gate.note("ready") is False
    assert gate.note("session") is False     # a session refresh mid-conversation is not a wake


def test_a_session_before_the_microphone_pipeline_waits_for_it():
    gate = agent_service.ReadyGate(clock=lambda: 0.0)
    gate.note("appstart")
    assert gate.note("session") is False
    assert gate.note("pipeline") is True


def test_the_latency_line_alone_still_announces_ready():
    """Another brain backend may never log a session line: the old signal still works."""
    gate = agent_service.ReadyGate(clock=lambda: 0.0)
    gate.note("appstart")
    gate.note("pipeline")
    assert gate.note("ready") is True


def test_a_missed_app_start_does_not_silence_the_next_wake():
    now = [0.0]
    gate = agent_service.ReadyGate(clock=lambda: now[0])
    for kind in ("appstart", "pipeline", "session"):
        gate.note(kind)
    now[0] = 120.0                            # a later wake whose "Starting app" line was missed
    assert gate.note("ready") is True
