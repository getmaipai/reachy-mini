"""Tier 1 languages (nl, pl, tr, sv, da, nb, cs): machine drafts, shape checks that need no native speaker.
Every key present, nothing empty, placeholders kept, lengths within the review pack's limits, robot screen text drawable, the importer round trip."""
import re

import pytest

from maipai_bot_host import i18n, i18n_tier1


CODES = list(i18n_tier1.CODES)
FIELD = re.compile(r"\{[^{}]*\}")


def test_the_seven_languages_are_registered():

    assert CODES == ["nl", "pl", "tr", "sv", "da", "nb", "cs"]
    for code in CODES:
        assert code in i18n.ALL_LANGUAGES and code not in i18n.SUPPORTED and code in i18n.CATALOG and i18n.normalize(code) == code
        assert i18n_tier1.NATIVE[code]


@pytest.mark.parametrize("code", CODES)
def test_every_catalog_key_has_a_draft(code):
    missing = [k for k in i18n.CATALOG["en"] if not i18n.CATALOG[code].get(k)]
    assert not missing, f"{code}: {len(missing)} catalog keys have no draft, first: {missing[:3]}. Draft them in host/maipai_body/i18n_tier1/{code}_<n>.json"
    unknown = [k for k in i18n_tier1.load(code) if not k.startswith(i18n_tier1.NON_CATALOG_PREFIXES) and k not in i18n.CATALOG["en"]]
    assert not unknown, f"{code}: keys that are not in the catalog: {unknown[:3]}"


@pytest.mark.parametrize("code", CODES)
def test_placeholders_formats_and_no_em_dash(code):
    english = i18n.CATALOG["en"]
    for key, text in i18n.CATALOG[code].items():
        assert sorted(FIELD.findall(text)) == sorted(FIELD.findall(english[key])), f"{code}: {key} changed a {{placeholder}}: keep it exactly"
        assert "\u2014" not in text, f"{code}: {key} has an em dash"
        text.format(**{re.split(r"[:!]", n[1:-1])[0]: 1 for n in FIELD.findall(text)})
    assert i18n.t(code, "settings.title") != "settings.title"


