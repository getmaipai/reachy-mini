"""MaiPai Reachy Mini's Python host: everything that touches the robot, behind the HAL seam in ``maipai_bot_host.hal``."""

from maipai_bot_host import identity as _identity
from maipai_bot_host import seams as _host_seams
from maipai_bot_host import services as _services

from maipai_body import bodies as _bodies
from maipai_body import brain_adapters as _brain_adapters
from maipai_body import reachy_dashboard as _dashboard
from maipai_body import expression as _expression
from maipai_body import host_seams as _seams

# Importing these three registers this robot's body table, dashboard hooks and expression hooks (its renderer, motion worker and step table) with the shared host.
_REGISTERED = (_bodies, _dashboard, _expression)

# The shared host framework (maipai-bot-host) never writes a bot's name; this package names itself once, here.
_identity.configure(
    _identity.BotIdentity(
        command="reachy-mini",
        api_prefix="/api/reachy-mini",
        settings_port_env="MAIPAI_REACHY_MINI_SETTINGS_PORT",
        settings_port_default=8051,
        product_name="Reachy",
        repo="getmaipai/reachy-mini",
        service_task="MaiPai Reachy Mini",
        capabilities=frozenset({"motion", "camera", "health_panel", "network_page", "time_page", "mind_view", "room_talk"}),
        brand_icon="/assets/brand/maipai-brand-icon.png",
        brand_title="MaiPai for Reachy Mini",
        persona_text=_brain_adapters.persona_text,
        stock_brain=_identity.StockBrain(
            label="Stock",
            description="Pollen's own conversation app, as the robot ships.",
            uses_cloud_service=True,
        ),
        nav=(
            ("home", "Home", "/", "M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10"),
            ("control", "Control", "/control", "M5 3l14 9-6 1.5L10 20z"),
            ("robot", "Robot", "/robot", "M12 3v3M7 8h10a3 3 0 013 3v5a3 3 0 01-3 3H7a3 3 0 01-3-3v-5a3 3 0 013-3zM9 13h.01M15 13h.01"),
            ("ai", "AI", "/settings/ai", "M9 4a3 3 0 00-3 3 3 3 0 00-2 5 3 3 0 002 5 3 3 0 003 3h1V4zM15 4a3 3 0 013 3 3 3 0 012 5 3 3 0 01-2 5 3 3 0 01-3 3h-1V4z"),
            ("voice", "Voice", "/settings/voice", "M4 9v6h4l5 4V5L8 9zM16 9a4 4 0 010 6M19 6a8 8 0 010 12"),
            ("health", "Health", "/health", "M3 12h4l2-6 4 12 2-6h6"),
            ("system", "System", "/settings/system", "M12 8a4 4 0 100 8 4 4 0 000-8zM3 12h2M19 12h2M12 3v2M12 19v2M5.6 5.6L7 7M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"),
        ),
    )
)

_services.configure(
    {
        "load_config": _brain_adapters.load_config,
        "pairing_path": _brain_adapters.pairing_path,
        "load_spec_assets": _brain_adapters.load_spec_assets,
        "load_normalizer": _brain_adapters.load_normalizer,
        "resample_audio": _brain_adapters.resample_audio,
        "local_stt_types": _brain_adapters.local_stt_types,
        "local_tts_types": _brain_adapters.local_tts_types,
        "pack_tts": _brain_adapters.pack_tts,
        "time_speech": _brain_adapters.time_speech,
    }
)

# The shared speech package (maipai_bot_host.speech) asks the bot for six things; seams.py answers them once.
_seams.configure()


def _settings_table():
    from maipai_body.settings_table import build

    return build()


# The settings page (maipai_bot_host.settings_ui) reads its page table from here on every render; the table is built on first use.
_host_seams.set_settings_table(_settings_table)
_host_seams.set_time_facts(lambda unit: __import__("maipai_body.time_facts", fromlist=["read"]).read(unit), None, None)
_host_seams.set_network_facts(lambda: __import__("maipai_body.network_facts", fromlist=["read"]).read())
