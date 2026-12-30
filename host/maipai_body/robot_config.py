"""Reachy configuration composition and optional body package wiring."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from maipai_bot_host import config as shared_config
from maipai_bot_host.config import HomeConfig, LlmConfig, RemoteConfig, StrictModel, UpdateConfig
from pydantic import Field, model_validator


class VoiceConfig(StrictModel):
    speculative_reply: bool = False


class MemoryNotesConfig(StrictModel):
    """Local memory for several adults as plain per-person notes files (maipai_packages/memory_notes)."""

    enabled: bool = False
    people: list[str] = Field(default_factory=list)  # lowercase names of the adults who have notes
    default_person: str = ""  # whose notes a turn uses when nobody was identified
    folder: str | None = None  # default: the notes folder beside the pairing file


class HomeAssistantConfig(StrictModel):
    """Home Assistant voice and camera snapshots (maipai_packages/home_assistant)."""

    enabled: bool = False
    url: str = ""
    token_env: str = "MAIPAI_HA_TOKEN"  # the NAME of the variable holding a long-lived access token, never the token
    trigger: str = "home assistant"  # a request that starts with these words goes to Home Assistant
    cameras: dict[str, str] = Field(default_factory=dict)  # spoken name -> camera entity, for example front door = "camera.front_door"
    allow_plain_http: bool = False  # an http:// address on your home network sends the token in clear text; off unless you accept that
    allow_remote: bool = False  # an address outside your home network, for Home Assistant or the model that reads camera pictures
    allow_unidentified: bool = False  # the robot recognizes nobody on its own: only when true may a turn with no named speaker use it
    speakers: list[str] = Field(default_factory=list)  # lowercase names allowed to use it; empty means any named speaker


class CodingCompanionConfig(StrictModel):
    """The coding companion (maipai_packages/coding_companion): the robot shows what a coding agent is doing."""

    enabled: bool = False
    show_request_text: bool = False  # off: the screen shows only "Needs you", "Working", "Finished"
    port: int = Field(default=8052, ge=1024, le=65535)  # on 127.0.0.1 only


class WakeWordMakerConfig(StrictModel):
    """Make your own wake word on this computer (maipai_packages/wake_word_maker): record, train, check, install."""

    enabled: bool = False
    folder: str | None = None  # default: the wakeword folder beside the pairing file


class PantryConfig(StrictModel):
    """Jokes, riddles, trivia and stories the host generates with your own model and keeps for the robot (maipai_packages/pantry)."""

    enabled: bool = False
    languages: list[str] = Field(default_factory=lambda: ["en"])
    daily_cap: int = 200  # model calls a day the pantry may use
    adult_humor: bool = False  # off: every record is for kids
    folder: str | None = None  # default: the pantry folder beside the pairing file


class InterpreterConfig(StrictModel):
    """Say a sentence, see its translation as captions (maipai_packages/interpreter). On here means the dashboard may switch it on; it starts off."""

    enabled: bool = False
    target_language: Literal["en", "es", "fr", "de", "pt", "it"] = "es"  # where the dashboard starts
class LanguageCoachConfig(StrictModel):
    """Lessons, flash cards and a quick quiz for Spanish, French, German, Portuguese and Italian (maipai_packages/language_coach). Works offline from its built-in phrases."""

    enabled: bool = False
    folder: str | None = None  # default: the language-coach folder beside the pairing file


class WebSearchConfig(StrictModel):
    """Web search for recent facts (Wikipedia for plain facts, Google or Bing News for recent news, then Yahoo and Brave in turn, then Startpage and DuckDuckGo; Wikipedia as a last resort), on for the built-in local brain unless disabled."""

    enabled: bool = True


class ChatMemoryConfig(StrictModel):
    """Remember small personal things said to the built-in model, in plain local notes (maipai_packages/memory_notes/chat_memory). On by default for the built-in model only."""

    enabled: bool = True


class SmarterUnderstandingConfig(StrictModel):
    """Work out what a spoken sentence needs (search, clock, math, chat, a command) with a small extra model that runs on this computer
    (brain/intent_router.py). On by default for the built-in model only; any failure falls back to the plain word patterns."""

    enabled: bool = True


class RecentChatsConfig(StrictModel):
    """Keep a private local copy of the last 50 built-in model turns for review."""

    enabled: bool = False


class PackagesConfig(StrictModel):
    """Optional local packages. They cost nothing while off; web search is on by default by owner decision."""

    memory_notes: MemoryNotesConfig = Field(default_factory=MemoryNotesConfig)
    home_assistant: HomeAssistantConfig = Field(default_factory=HomeAssistantConfig)
    coding_companion: CodingCompanionConfig = Field(default_factory=CodingCompanionConfig)
    wake_word_maker: WakeWordMakerConfig = Field(default_factory=WakeWordMakerConfig)
    pantry: PantryConfig = Field(default_factory=PantryConfig)
    interpreter: InterpreterConfig = Field(default_factory=InterpreterConfig)
    language_coach: LanguageCoachConfig = Field(default_factory=LanguageCoachConfig)
    web_search: WebSearchConfig = Field(default_factory=WebSearchConfig)
    recent_chats: RecentChatsConfig = Field(default_factory=RecentChatsConfig)
    chat_memory: ChatMemoryConfig = Field(default_factory=ChatMemoryConfig)
    smarter_understanding: SmarterUnderstandingConfig = Field(default_factory=SmarterUnderstandingConfig)


class SettingsPageConfig(StrictModel):
    """lan = true lets a phone on your Wi-Fi open the settings page, with the settings token."""

    lan: bool = False


class LocalStackConfig(StrictModel):
    """The minimal local stack (brain_setup): written by the Brain page, read by the host to start the model server."""

    enabled: bool = False
    choice: Literal["tiny", "small", "medium", "large", "legacy_small", "legacy_better", "better"] = "tiny"


class RobotConfig(StrictModel):
    brain: Literal["llm", "home", "standalone"] = "llm"
    brain_route: Literal["custom", "stock"] = "custom"
    llm: LlmConfig = Field(default_factory=LlmConfig)
    home: HomeConfig = Field(default_factory=HomeConfig)
    voice: VoiceConfig = Field(default_factory=VoiceConfig)
    packages: PackagesConfig = Field(default_factory=PackagesConfig)
    settings: SettingsPageConfig = Field(default_factory=SettingsPageConfig)
    remote: RemoteConfig = Field(default_factory=RemoteConfig)
    update: UpdateConfig = Field(default_factory=UpdateConfig)
    local_stack: LocalStackConfig = Field(default_factory=LocalStackConfig)

    @model_validator(mode="before")
    @classmethod
    def normalize_brain_alias(cls, value):
        if isinstance(value, dict) and value.get("brain") == "standalone":
            value = dict(value)
            value["brain"] = "llm"
        return value


def build_brain(config: RobotConfig, **home_dependencies):
    """Select the configured answering brain."""
    brain = shared_config.build_brain(config, **home_dependencies)
    if config.brain == "home":
        return brain
    notes = config.packages.memory_notes
    if notes.enabled:  # imported only when switched on
        from maipai_body.paths import data_dir
        from maipai_packages.memory_notes import Notes, NotesStore

        folder = Path(notes.folder) if notes.folder else data_dir() / "notes"
        brain.memory = Notes(NotesStore(folder), notes.people, notes.default_person)
        brain.handlers.append(brain.memory)
    if config.packages.interpreter.enabled:  # imported only when switched on; first, so a translated sentence is not also a note or a Home Assistant request
        from maipai_packages.interpreter import configure

        brain.handlers.insert(0, configure(config).handler())
    # The web-search package is imported by the own-LLM gate only after its robot.toml switch is on.
    coding = config.packages.coding_companion
    if coding.enabled:  # the spoken status request; the endpoint is started by the host app
        from maipai_body.paths import data_dir
        from maipai_packages.coding_companion import shared_status
        from maipai_packages.coding_companion.handler import CodingStatusHandler
        from maipai_packages.coding_companion.server import configure as configure_coding_companion

        configure_coding_companion(data_dir=data_dir)  # the token file lives in this robot's data folder
        shared_status().show_request_text = coding.show_request_text
        brain.handlers.append(CodingStatusHandler(shared_status()))
    ha = config.packages.home_assistant
    if ha.enabled:
        from maipai_bot_host import child_gate

        from maipai_packages.home_assistant import HomeAssistant
        from maipai_packages.home_assistant.client import image_question

        brain.handlers.append(
            HomeAssistant(
                ha.url,
                token_env=ha.token_env,
                trigger=ha.trigger,
                cameras=ha.cameras,
                language=config.home.language,
                allow_plain_http=ha.allow_plain_http,
                allow_remote=ha.allow_remote,
                model_url=config.llm.url,
                allow_unidentified=ha.allow_unidentified,
                speakers=ha.speakers,
                child_present=child_gate.any_present,
                ask_model=image_question(config.llm.url, config.llm.model, config.llm.api_key_env) if config.llm.url else None,
            )
        )
    return brain


def example_template_path() -> Path:
    """robot.example.toml: inside the installed package, or beside it in a checkout."""
    here = Path(__file__).resolve()
    for candidate in (here.parent / "robot.example.toml", here.parents[1] / "robot.example.toml"):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("robot.example.toml is missing from this install; reinstall the host")


def load_config(path: str | Path | None = None) -> RobotConfig:
    """Compose Reachy's schema and example with the shared TOML reader."""
    return shared_config.load_config(
        path, config_type=RobotConfig, template_path=example_template_path()
    )
