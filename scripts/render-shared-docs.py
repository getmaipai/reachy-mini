#!/usr/bin/env python3
"""Render shared host user pages with Reachy Mini names."""
from __future__ import annotations

import argparse
import re
from pathlib import Path


PAGE_TYPE = {"index": "reference", "glossary": "reference", "settings": "reference", "faq": "reference", "languages": "reference", "privacy": "explanation", "security": "explanation"}


def front_matter(name: str, body: str) -> str:
    """Front matter that makes a rendered page a published user page (type and audience, per the org docs standard)."""
    match = re.search(r"^# (.+)$", body, re.M)
    title = match.group(1).strip() if match else name
    return '---\ntitle: "%s"\ntype: %s\naudience: user\n---\n' % (title.replace('"', "'"), PAGE_TYPE.get(Path(name).stem, "how-to"))


NOTICE = "> **Not available yet.** This page is about MaiPai Mini AI and your own AI, which work without MaiPai Home. It is not ready and has not been tested on a robot. For local AI today, use MaiPai Home. What works today is [the MaiPai Agent](../agent/index.md)."


def with_notice(body: str) -> str:
    """Put the not-available notice after the page's summary paragraph (the full local AI is not released)."""
    heading = re.search(r"^# .+\n+", body, re.M)
    if not heading:
        return body
    para = re.match(r"([^\n]+(?:\n[^\n#>|\-*\d][^\n]*)*)\n", body[heading.end():])
    if not para:
        return body
    cut = heading.end() + para.end()
    return body[:cut] + "\n" + NOTICE + "\n" + body[cut:]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="../commons/bot-host/docs")
    args = parser.parse_args()
    source = Path(args.source).resolve() / "user"
    target = Path(__file__).resolve().parents[1] / "docs/user/shared"
    target.mkdir(parents=True, exist_ok=True)
    for page in sorted(source.glob("*.md")):
        body = page.read_text()
        for token, value in (("{{robot}}", "your robot"), ("{{command}}", "reachy-mini"), ("{{brand}}", "MaiPai for Reachy Mini")):
            body = body.replace(token, value)
        (target / page.name).write_text(
            front_matter(page.name, body) + "[//]: # (Generated; edit the source in commons bot-host/docs)\n" + with_notice(body).rstrip() + "\n"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
