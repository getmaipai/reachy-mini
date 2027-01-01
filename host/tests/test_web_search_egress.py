"""Web search is on by default, so the egress check allows its hosts and the privacy page names them."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

from maipai_body.measure import netcapture as nc
from maipai_packages.web_search import search

ROOT = Path(__file__).resolve().parents[2]
ENGINE_HOSTS = {"yahoo": "search.yahoo.com", "brave": "search.brave.com", "startpage": "www.startpage.com", "duckduckgo": "html.duckduckgo.com"}
PAGE_NAMES = ("Wikipedia", "Google News", "Bing News", "Yahoo", "Brave", "Startpage", "DuckDuckGo")


def _searched_hosts() -> set[str]:
    urls = [search._WIKI_URL, *(url for _name, url in search._NEWS_FEEDS)]
    return {urlsplit(url).hostname for url in urls} | {ENGINE_HOSTS[engine] for engine in search.ENGINES}


def _packet(host: str, port: int = 443) -> nc.Group:
    return nc.Group("tcp", host, port, {"198.51.100.7"}, flows=1, packets=4, bytes_out=400)


def test_plan_hc11a_hp3_every_host_web_search_asks_is_on_the_egress_list():
    rows = nc.label_groups([_packet(host) for host in sorted(_searched_hosts())], nc.HubTarget("192.0.2.10"))
    assert nc.passes(rows), [row.host for row in rows if not row.listed]
    assert _searched_hosts() == set(nc.WEB_SEARCH_HOSTS)


def test_plan_hc11a_hp3_other_hosts_and_ports_stay_unlisted():
    rows = nc.label_groups([_packet("mail.yahoo.com"), _packet("en.wikipedia.org", 80)], nc.HubTarget("192.0.2.10"))
    assert not any(row.listed for row in rows)


def test_plan_hc11a_hp3_the_privacy_page_names_every_search_source():
    page = (ROOT / "docs/user/reachy-mini-privacy.md").read_text()
    assert [name for name in PAGE_NAMES if name not in page] == []
