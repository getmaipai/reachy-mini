"""HC12: a BodyLost raised while the conversation loop is built still reaches
the body_lost state log, instead of being swallowed by the generic build handler.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from maipai_bot_host.hal.errors import BodyLost
from maipai_bot_host.link.store import PairingStore

from maipai_body import app as app_module
from maipai_body.app import run_paired_body
from maipai_body.bodies.reachy_mini.fake import FakeReachyMiniClient

from tests.test_link_lifecycle import _result


def _run_with_build_side_effect(tmp_path, side_effect):
    client = FakeReachyMiniClient()
    pairing_store = PairingStore(tmp_path / "pairing.json")
    pairing_store.save(_result().pairing)
    link = SimpleNamespace(
        state=SimpleNamespace(paired=True),
        pairing_store=pairing_store,
        hub_client=SimpleNamespace(session_cookie="real-cookie", active_base_url=None),
    )
    with patch.object(app_module, "_build_conversation_loop", side_effect=side_effect):
        run_paired_body(client, link, threading.Event(), cache_dir=Path("/tmp/models"))


def test_plan_hc12_build_failure_logs_body_lost(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="maipai_body.app")
    _run_with_build_side_effect(tmp_path, BodyLost("the head stopped answering"))

    assert "state: body_lost" in caplog.text


def test_build_failure_logs_body_lost(tmp_path, caplog):
    test_plan_hc12_build_failure_logs_body_lost(tmp_path, caplog)


def test_plan_hc12_other_build_failures_stay_plain_errors(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="maipai_body.app")
    _run_with_build_side_effect(tmp_path, RuntimeError("the download failed"))

    assert "failed to build the conversation loop" in caplog.text
    assert "state: body_lost" not in caplog.text


def test_plan_hc12_loop_body_lost_still_logs_body_lost(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="maipai_body.app")
    fake_loop = MagicMock()
    fake_loop.snapshot.return_value = {"activity": "idle", "muted": False, "tracking": False}
    fake_loop.run.side_effect = BodyLost("the body went away mid turn")

    with patch.object(app_module, "_build_conversation_loop", return_value=fake_loop):
        client = FakeReachyMiniClient()
        pairing_store = PairingStore(tmp_path / "pairing.json")
        pairing_store.save(_result().pairing)
        link = SimpleNamespace(
            state=SimpleNamespace(paired=True),
            pairing_store=pairing_store,
            hub_client=SimpleNamespace(session_cookie="real-cookie", active_base_url=None),
        )
        run_paired_body(client, link, threading.Event(), cache_dir=Path("/tmp/models"))

    assert "state: body_lost" in caplog.text
