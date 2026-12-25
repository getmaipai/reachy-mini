"""Wake-first on this robot: only the seam. The rule (a body never speaks asleep) is commons `maipai_bot_host.speech.wake_first`
(capability wake_first); `speak` is re-exported here because the kit asks for it by this name.

The seam is three callables the kit passes in: `asleep()` (the main loop reads the pose: head down, eyes shut), `wake()` and `tucked()`
(carried or fallen: speech with no wake motion)."""
from maipai_bot_host.speech.wake_first import POLL_S, speak  # noqa: F401  (agent_service and its tests read these here)
