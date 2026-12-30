"""HC12: the boot path of `run_paired_body`, driven end to end on the fake body.

A body that drops out while the conversation loop is being built must reach the
body_lost state log like any other outage, and every other build failure stays a
plain error line.
"""

from __future__ import annotations

import logging
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from maipai_bot_host.hal.errors import BodyLost
from maipai_bot_host.link.store import PairingStore

from maipai_body import app as app_module
from maipai_body.app import run_paired_body
from maipai_body.bodies.reachy_mini.fake import FakeReachyMiniClient
from tests.test_link_lifecycle import _result


def _paired_link(tmp_path):
    """The link shape `run_paired_body` needs once pairing succeeded."""
    pairing_store = PairingStore(tmp_path / "pairing.json")
    pairing_store.save(_result().pairing)
    return SimpleNamespace(
        state=SimpleNamespace(paired=True),
        pairing_store=pairing_store,
        hub_client=SimpleNamespace(session_cookie="real-cookie", active_base_url=None),
    )


def _run(tmp_path, *, build_side_effect=None, build_return=None, stop_event=None):
    client = FakeReachyMiniClient()
    link = _paired_link(tmp_path)
    patches = []
    if build_side_effect is not None:
        patches.append(
            patch.object(app_module, "_build_conversation_loop", side_effect=build_side_effect)
        )
    if build_return is not None:
        patches.append(
            patch.object(app_module, "_build_conversation_loop", return_value=build_return)
        )
    for entered in patches:
        entered.start()
    try:
        run_paired_body(
            client, link, stop_event or threading.Event(), cache_dir=tmp_path / "models"
        )
    finally:
        for entered in reversed(patches):
            entered.stop()
    return client


def test_plan_hc12_build_failure_logs_body_lost(tmp_path, caplog):
    """The body stops answering during the model download: the outer state log says body_lost."""
    caplog.set_level(logging.INFO, logger="maipai_body.app")

    _run(tmp_path, build_side_effect=BodyLost("the head stopped answering"))

    assert "state: body_lost" in caplog.text


def test_plan_hc12_other_build_failures_stay_plain_errors(tmp_path, caplog):
    """A failed download is not an outage: it stays one error line and no body_lost state."""
    caplog.set_level(logging.INFO, logger="maipai_body.app")

    _run(tmp_path, build_side_effect=RuntimeError("the download failed"))

    assert "failed to build the conversation loop" in caplog.text
    assert "state: body_lost" not in caplog.text


def test_plan_hc12_loss_during_the_loop_logs_body_lost(tmp_path, caplog):
    """A loss after the loop is running reaches the same state log, through the outer handler."""
    caplog.set_level(logging.INFO, logger="maipai_body.app")
    loop = MagicMock()
    loop.snapshot.return_value = {"activity": "idle", "muted": False, "tracking": False}
    loop.run.side_effect = BodyLost("the body went away mid turn")

    _run(tmp_path, build_return=loop)

    assert "state: body_lost" in caplog.text


def test_plan_hc12_every_boot_ends_with_the_stopped_state(tmp_path, caplog):
    """Whichever branch ends the boot, the last state line is stopped."""
    caplog.set_level(logging.INFO, logger="maipai_body.app")
    loop = MagicMock()
    loop.snapshot.return_value = {"activity": "idle", "muted": False, "tracking": False}
    loop.run.side_effect = lambda event: event.wait(5.0)

    _run(tmp_path, build_return=loop)

    states = [line.split("state: ", 1)[1] for line in caplog.text.splitlines() if "state: " in line]
    assert states[0] == "starting"
    assert states[-1] == "stopped"