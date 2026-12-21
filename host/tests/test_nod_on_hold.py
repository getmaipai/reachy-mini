"""HUM-33: the host asks the run loop to nod on a thinking pause, with the shared calibrated nod."""
import inspect

from maipai_body import app
from maipai_body.expression.envelope import REACHY_MINI_EXPRESSION_ENVELOPE


def test_the_run_loop_is_built_with_the_nod_on():
    assert "nod_on_hold=True" in inspect.getsource(app)


def test_the_nod_is_small():
    assert 0.15 <= REACHY_MINI_EXPRESSION_ENVELOPE["nod"].pitch_fraction <= 0.25
