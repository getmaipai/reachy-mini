"""Brain rediscovery, Reachy's seam: the multicast announcement and the lost, found and repoint events are commons
(maipai_bot_host.link.rediscovery, capability brain_rediscovery). agent_service binds the socket and acts on the events."""
from maipai_bot_host.link.rediscovery import (  # noqa: F401  (agent_service and the tests read these here)
    GROUP,
    MAGIC,
    PORT,
    Announcement,
    Rediscovery,
    listen_once,
    make_announcement,
    parse_announcement,
)
