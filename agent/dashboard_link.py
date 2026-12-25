"""Where this robot's server dashboard is, for the check-in.

The dashboard runs on the owner's computer, so the robot cannot know its address. `scripts/dashboard-run.sh start` writes the
address into the kit folder (dashboard-url) and `stop` empties the file. The check-in sends the address as `dashboard_url`, or an
empty string for an emptied file (Home clears its link then); with no file it sends nothing, so a link typed in Home stays.
Home keeps only an http or https address of at most 200 characters with no sign-in in it, so the same rule is applied here.
"""
import os
import re
from urllib.parse import urlsplit

MAX_LENGTH = 200
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard-url")


def valid(url):
    """The address when it is a plain http or https link with a host and no user name or password, else None."""
    if not isinstance(url, str):
        return None
    url = url.strip()
    if not url or len(url) > MAX_LENGTH or re.search(r"\s", url):
        return None
    try:
        parts = urlsplit(url)
        parts.port
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None or parts.password is not None:
        return None
    return url


def read(path=None):
    """The address in the file; "" for an emptied file (the dashboard was stopped); None when there is no file or it holds something Home would refuse."""
    try:
        with open(path or os.environ.get("AGENT_DASHBOARD_URL_FILE") or FILE, encoding="utf-8") as handle:
            text = handle.read(MAX_LENGTH + 2)
    except (OSError, UnicodeDecodeError):
        return None
    return "" if not text.strip() else valid(text)
