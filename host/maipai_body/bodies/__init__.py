"""One profile per supported body, each behind the HAL seam in ``maipai_bot_host.hal``.

The table of bodies is this robot's: `MAIPAI_BODY` selects a row through ``maipai_bot_host.bodies.registry.selected``. The default is the
Reachy Mini; `fake` is the recorded replay body in `bodies/fake` (no daemon, no hardware), for development and tests.
"""

from maipai_bot_host.bodies.registry import BodyEntry, register_bodies

DEFAULT_BODY = "reachy_mini"

BODIES = register_bodies(
    (
        BodyEntry("reachy_mini", ("reachy_mini", "reachy-mini", "reachy")),
        BodyEntry("fake", ("fake", "fake_replay")),
    ),
    default=DEFAULT_BODY,
)
