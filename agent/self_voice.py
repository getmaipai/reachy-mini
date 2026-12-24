"""The robot never takes its own voice, or a replay of it, for a person. The guard is shared by every bot:
maipai_bot_host.speech.self_voice. This file keeps the names the agent and its tests read."""

from maipai_bot_host.speech.self_voice import (  # noqa: F401  (the agent and its tests read these here)
    EDGES_HZ,
    FRAME,
    HANGOVER_S,
    KEEP_S,
    MATCH,
    MAX_LAG,
    MIN_RMS,
    RATE,
    WINDOW,
    SelfVoiceGuard,
    picture,
    rms,
)
