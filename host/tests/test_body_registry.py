from maipai_bot_host.bodies.registry import selected

import maipai_body  # noqa: F401  (registers this robot's body table)


def test_this_robots_table_selects_its_bodies_and_falls_back_to_reachy_mini():
    assert selected({}).id == "reachy_mini"
    assert selected({"MAIPAI_BODY": "something-else"}).id == "reachy_mini"
    assert selected({"MAIPAI_BODY": " fake "}).id == "fake"
    assert selected({"MAIPAI_BODY": "REACHY-MINI"}).id == "reachy_mini"
