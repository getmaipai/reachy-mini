"""Outage lines have several recordings: picked at random, never the same one twice running, and never two voices mixed."""
import json
import os
import random

import clip_rules
import home_clips
from test_home_clips import BUNDLED, FakeHome

LINES = ("brain.lost", "brain.back", "brain.retry")


def bundled_ids():
    return list(clip_rules.load_pack(BUNDLED))


def test_each_outage_line_has_three_bundled_recordings():
    pack = clip_rules.load_pack(BUNDLED)
    for base in LINES:
        found = clip_rules.variants(base, pack)
        assert len(found) == 3
        assert all(os.path.getsize(pack[i]) > 1000 for i in found)


def test_a_line_is_never_picked_twice_running():
    pack = clip_rules.load_pack(BUNDLED)
    rng, last, seen = random.Random(1), None, set()
    for _ in range(60):
        picked = clip_rules.pick_line("brain.lost", pack, None, last, rng)
        assert picked != last
        last = picked
        seen.add(picked)
    assert len(seen) == 3


def test_homes_voice_is_used_for_every_variant_it_recorded(tmp_path):
    home = str(tmp_path / "home-clips")
    assert home_clips.sync(FakeHome().get, BUNDLED, home) == "updated"
    assert os.path.exists(os.path.join(home, "brain_lost_3.wav"))


def test_a_home_without_the_variants_still_syncs_and_no_bundled_voice_is_mixed_in(tmp_path):
    pack = clip_rules.load_pack(BUNDLED)
    old = FakeHome(drop=tuple(i for base in LINES for i in clip_rules.variants(base, pack) if i != base))
    home = str(tmp_path / "home-clips")
    assert home_clips.sync(old.get, BUNDLED, home) == "updated"
    for seed in range(10):
        assert clip_rules.pick_line("brain.lost", pack, home, None, random.Random(seed)) == "brain.lost"


def test_the_installer_sends_every_module_and_the_recorded_lines():
    agent = os.path.dirname(BUNDLED)
    with open(os.path.join(agent, "install.sh")) as f:
        script = f.read()
    missing = [n for n in sorted(os.listdir(agent)) if (n.endswith(".py") or n == "clips") and f'"$HERE/{n}"' not in script]
    assert missing == []
