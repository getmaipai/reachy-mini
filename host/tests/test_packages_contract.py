"""Every optional package follows the shared package contract (maipai_bot_host.packages_contract)."""

from __future__ import annotations

from pathlib import Path

from maipai_bot_host.packages import PackageRegistry, PackageSpec
from maipai_bot_host.packages_contract import assert_contract, check_package

from maipai_body.robot_config import PackagesConfig
from maipai_packages.specs import SPECS, register_all

HOST_DIR = Path(__file__).resolve().parents[1]

# package name -> why it does not follow the contract yet. Never weaken the contract; fix the package and remove the entry.
NOT_YET_FOLLOWING: dict[str, str] = {}


def _following():
    return [s for s in SPECS if s.name not in NOT_YET_FOLLOWING]


def test_exactly_the_listed_packages_are_skipped():
    assert sorted(NOT_YET_FOLLOWING) == []
    assert len(_following()) == len(SPECS) == 8


def test_all_eight_packages_are_registered_and_folders_match():
    assert sorted(s.name for s in SPECS) == sorted(p.name for p in (HOST_DIR / "maipai_packages").iterdir() if (p / "__init__.py").is_file())
    assert len(SPECS) == 8


def test_packages_follow_the_contract():
    assert_contract(_following(), source_root=HOST_DIR)


def test_not_yet_following_entries_really_fail():
    for spec in SPECS:
        if spec.name in NOT_YET_FOLLOWING:
            assert check_package(spec, source_root=HOST_DIR), f"{spec.name} now passes; remove it from NOT_YET_FOLLOWING."


def test_a_package_that_imports_the_body_still_fails(tmp_path):
    folder = tmp_path / "maipai_packages" / "bad_one"
    folder.mkdir(parents=True)
    (folder / "__init__.py").write_text('"""A bad package."""\n\nfrom maipai_body import paths\n\n__all__ = ["paths"]\n')
    spec = PackageSpec("bad_one", "maipai_packages.bad_one", "Imports the body.")
    problems = check_package(spec, source_root=tmp_path)
    assert any("imports maipai_body" in p for p in problems), problems


def test_default_enabled_matches_robot_config():
    config = PackagesConfig()
    for spec in SPECS:
        assert spec.default_enabled == getattr(config, spec.name).enabled, spec.name


def test_register_all_is_repeatable():
    reg = PackageRegistry()
    register_all(reg)
    register_all(reg)
    assert reg.names() == sorted(s.name for s in SPECS)
