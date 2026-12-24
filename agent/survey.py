"""The room survey: a few natural glances, one picture per look, sent to MaiPai Home's place memory.

The glance plan, the look-by-look run, the log line and the trigger are shared by every bot: maipai_bot_host.presence.room_survey.
This file keeps the names the agent and its tests read (the shared module is pure Python, so the kit service and the robot-side
helper can both import it).
"""
from maipai_bot_host.presence.room_survey import (  # noqa: F401  (the agent and its tests read these here)
    GLANCE_LIMIT_DEG,
    HEAD_ALONE_DEG,
    Trigger,
    _pause,
    _turned,
    describe,
    glance_plan,
    run_survey,
)
