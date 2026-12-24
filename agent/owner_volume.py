"""The owner's speaker volume, set by a spoken command. The rule is shared by every bot: maipai_bot_host.speech.volume_setting
(settings key AGENT_VOLUME in the kit's agent.env)."""

from maipai_bot_host.speech.volume_setting import MAX_LEVEL, MIN_LEVEL, STEP, clamp_level, store  # noqa: F401
