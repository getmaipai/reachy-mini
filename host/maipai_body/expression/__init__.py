"""The expression package: the primitive vocabulary, rendered on a body's HAL seam.

``dev.md`` section 5 names this a catalog package
(``platforms: [bot]``, category "Robot body"), consumed by the household
runtime once it exists. This repo already carries its optional packages
under ``maipai_packages``, and the shared engine arrives with the pin
(``maipai_bot_host.expression.engine``), so the only piece still missing
is the runtime that hosts them. This package therefore sits in
``maipai_body/expression`` beside them: the reasoning
``docs/dev/local-ai/design-reachy-mini-2026-09-27.md`` section 2 gives for
the household runtime living on Home's TypeScript on Bun applies here in
reverse, since this code directly drives the seam's actuator, not
household records. It moves under the package tree the day a runtime can
host it; nothing about its own design changes when it does.

Importing this package registers every body's own renderer
(``renderers.register_renderer``) so ``ExpressionEngine`` can look one
up by profile id without hardcoding a single body's module.
The engine itself is shared (``maipai_bot_host.expression.engine``). This package hands it this
body's motion worker and step table through ``seams.set_expression_hooks``, so it must be
imported before any ``ExpressionEngine`` is built; ``maipai_body/__init__.py`` does.
"""

from maipai_bot_host import seams as _seams
from maipai_bot_host.expression.hooks import ExpressionHooks, MotionKit

from . import reachy_mini_renderer as _reachy_mini_renderer  # registers "reachy_mini"
from .motion_worker import MotionLayer, MotionTarget, MotionWorker, entry_blend_seconds

_seams.set_expression_hooks(
    "reachy_mini",
    ExpressionHooks(
        motion=MotionKit(
            worker_factory=MotionWorker,
            layer=MotionLayer,
            target=MotionTarget,
            entry_blend_seconds=entry_blend_seconds,
            build_steps=_reachy_mini_renderer.build_steps,
        )
    ),
)
