"""The smile model: only the seam. Its input, its score and `load` are commons `maipai_bot_host.vision.expression_model`
(capability expression_model); smile_reflex.py reads them here."""
import os

os.environ["ORT_DISABLE_TELEMETRY"] = "1"   # onnxruntime phones home to Microsoft unless this is set before it is imported; the kit sends nothing out

from maipai_bot_host.vision.expression_model import (  # noqa: F401  (the kit and its tests read these here)
    HAPPY,
    MEAN,
    SIZE,
    SMILE_AT,
    STD,
    happiness,
    load,
    prepare,
)
