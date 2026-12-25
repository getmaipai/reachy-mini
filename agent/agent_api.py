"""The body agent: a small HTTP API on the robot that the host on the brain computer can call. The shared `maipai_bot_host.link.body_api`
with this robot's setting named in the refusal."""
from maipai_bot_host.link import body_api as _api
from maipai_bot_host.link.body_api import DEFAULT_PORT, MAX_BODY, NAME, RING, make_server, rss_mb  # noqa: F401


class Agent(_api.BodyApi):
    def __init__(self, set_look, play_clip, health, allowed_sources):
        super().__init__(set_look, play_clip, health, allowed_sources, "MAIPAI_REACHY_HUB_ADDRESS to the brain computer's address")
