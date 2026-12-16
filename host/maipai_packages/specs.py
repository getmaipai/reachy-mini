"""Registers the optional feature packages this robot carries with the shared package registry.

Registering costs nothing: no package is imported here. The runtime still imports each package from `maipai_body` when robot.toml
switches it on; `default_enabled` mirrors the defaults in `maipai_body/robot_config.py` (a test keeps them equal).
"""

from __future__ import annotations

from maipai_bot_host.packages import PackageRegistry, PackageSpec, registry

SPECS: tuple[PackageSpec, ...] = (
    PackageSpec("coding_companion", "maipai_packages.coding_companion", "Shows what a coding agent on this computer is doing, with the ring light and one soft tone."),
    PackageSpec("home_assistant", "maipai_packages.home_assistant", "Sends spoken requests to Home Assistant and answers questions about camera snapshots, all on the local network."),
    PackageSpec("interpreter", "maipai_packages.interpreter", "Shows the translation of what you say as captions and says it aloud."),
    PackageSpec("language_coach", "maipai_packages.language_coach", "Gives lessons, flash cards and a short quiz for five languages, offline from built-in phrases."),
    PackageSpec("memory_notes", "maipai_packages.memory_notes", "Remembers, forgets and reads back personal notes, one plain text file per person."),
    PackageSpec("pantry", "maipai_packages.pantry", "Keeps a shelf of jokes, riddles, trivia and stories made with your own model."),
    PackageSpec("wake_word_maker", "maipai_packages.wake_word_maker", "Records clips on the settings page and trains your own wake word on this computer."),
    PackageSpec("web_search", "maipai_packages.web_search", "Looks up recent facts on the web for spoken questions.", default_enabled=True),  # on by default, as in robot_config
)


def register_all(target: PackageRegistry = registry) -> None:
    """Register every package once; calling it again on the same registry is a no-op."""
    known = set(target.names())
    for spec in SPECS:
        if spec.name not in known:
            target.register(spec)
