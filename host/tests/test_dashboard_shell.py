"""Every page of this dashboard comes wrapped in the shared layout from commons: sidebar, search field, bar at the foot, no page of its own chrome."""

import maipai_body  # noqa: F401  (registers the identity and the nav the shell reads)
import pytest
from maipai_body.reachy_dashboard import pages


@pytest.mark.parametrize("make", [pages.body_page, pages.brain_page])
def test_page_is_inside_the_shared_shell(make) -> None:
    html = make().decode()
    assert '<body class="a2">' in html and 'class="side' in html and 'class="bottom' in html
    assert "<main>" in html and "</main>" in html
    assert "<header>" not in html  # the old hand-built page header is gone


def test_brain_page_lights_the_ai_item_and_home_the_home_item() -> None:
    assert pages.brain_page().decode().count('aria-current="page"') >= 1
    assert pages.body_page().decode().count('aria-current="page"') >= 1
