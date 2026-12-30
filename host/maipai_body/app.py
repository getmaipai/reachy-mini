"""MaiPai Reachy Mini's host app: the daemon's one running app, and a fake-body mode for development.

Registered under the ``reachy_mini_apps`` entry point (``pyproject.toml``) as ``MaiPaiBody``. Builds the Reachy
Mini client through the HAL seam from the ``ReachyMini`` handle the daemon hands it, holds neutral, logs one
line per state change, and honors ``stop_event`` and SIGINT within one second while unpaired; once the hub
link reports paired, hands off to the real ``ConversationLoop`` (audio, wake word, STT/turn/TTS against the
hub, expression, and face recognition) for the rest of the process's life. ``run_paired_body`` is that whole path.

``MAIPAI_BODY=fake python -m maipai_body.app`` runs the same host services (the hub link when a hub is set, the
health document and the settings page) over the recorded fake body in ``bodies/fake``, with no daemon and no
hardware.

One caveat to the sub-second-stop contract: once paired, ``_build_conversation_loop`` runs on its own daemon
thread while this function polls ``stop_event``. A stop or SIGINT mid-download is honored within one poll
interval, abandoning the in-progress build; that download continues or not on its own daemon thread, which is
moot since the process is exiting.
"""

from __future__ import annotations

import errno
import importlib.metadata
import logging
import math
import os
import signal
import sys
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from maipai_bot_host import service_threads
from maipai_bot_host.expression.engine import ExpressionEngine
from maipai_bot_host.hal.errors import BodyLost
from maipai_bot_host.hal.seam import (
    AntennaPositions,
    HeadActuator,
    HeadPose,
    Indicator,
    NullIndicator,
)
from maipai_bot_host.indicator.director import EyesDirector
from maipai_bot_host.presence.gaze_attend import GazeInterest
from maipai_bot_host.indicator.live import LiveCaptureTap
from maipai_bot_host.initiative.alarm import AlarmController, chime_samples
from maipai_bot_host.link import HubLinkClient, PairingStore, discover_hub
from maipai_bot_host.link.discovery import DiscoverHub
from maipai_bot_host.link.commands import (
    COMMAND_PHRASES,
    CommandRouter,
    LocalCommand,
    LocalTimers,
)
from maipai_bot_host.link.lifecycle import LinkLifecycle
from maipai_bot_host.link.offline import OfflineRungs
from maipai_bot_host.link.prints import PrintSync
from maipai_bot_host.link.roster import RosterPoller
from maipai_bot_host.link.rung0 import Rung0Cues
from maipai_bot_host.link.state import StateReporter
from maipai_bot_host.link.state_machine import (
    DEFAULT_SLEEP_AFTER_MINUTES,
    LinkPhase,
    LinkStateMachine,
)
from maipai_bot_host.link.supervisor import LinkSupervisor
from maipai_bot_host.link.timesync import ClockSync, system_clock_setter
from maipai_bot_host.presence.entries import presence_entries_from
from maipai_bot_host.presence.motor_health import MotorHealth
from maipai_bot_host.presence.thermal import ThermalMonitor
from maipai_bot_host.settings_keys import power_warn_at
from maipai_bot_host.speech.capture import AudioCapture
from maipai_bot_host.speech.follow_up import FollowUpPolicy, PeopleDirectory
from maipai_bot_host.speech.models import (
    EMBEDDING,
    MELSPECTROGRAM,
    WAKE_PHRASE,
    ensure_wakeword_models,
)
from maipai_bot_host.speech.offline_clips import (
    AssetUnavailable,
    ClipsUnavailable,
    CodeAnnouncer,
    ManifestError,
    OfflineSpeaker,
    alarm_child_clip_ids,
    alarm_clip_ids,
    ensure_clip_bundle,
)
from maipai_bot_host.speech.playback import AudioPlayback
from maipai_bot_host.speech.stt_stream import SttStreamClient
from maipai_bot_host.speech.tts_playback import TtsPlaybackClient
from maipai_bot_host.speech.turn_client import TurnClient
from maipai_bot_host.speech.wake import OpenWakeWordEngine, WakeScorer
from maipai_bot_host.vision.embed import ensure_embedder
from maipai_bot_host.vision.gallery import FaceGallery
from maipai_bot_host.vision.models import SFACE

from maipai_body.paths import data_dir as _data_dir
from maipai_body.paths import default_pairing_path as _default_pairing_path
from maipai_body.paths import models_cache_dir as _default_models_cache_dir

try:
    import reachy_mini
    from maipai_bot_host.run_loop import ConversationLoop
    from maipai_bot_host.vision.watch import VisionWatch
    from reachy_mini import ReachyMini, ReachyMiniApp

    from maipai_body.bodies.reachy_mini.client import ReachyMiniClient
    from maipai_body.bodies.reachy_mini.eyes_client import EyesClient
    from maipai_body.bodies.reachy_mini.motors import DaemonMotorBus, MotorGate
    from maipai_body.bodies.reachy_mini.profile import REACHY_MINI_PROFILE

    _reachy_imported = True
except ImportError:
    reachy_mini = None
    ReachyMini = Any
    _reachy_imported = False
    VisionWatch = Any

    class ReachyMiniApp:
        """Tiny runner shim used when the Reachy Mini SDK is not installed (the fake body needs no SDK)."""

        settings_app = None

        def __init__(self, *args, **kwargs) -> None:
            pass

        def wrapped_run(self) -> None:
            self.run(None, threading.Event())

        def stop(self) -> None:
            pass

    class _MissingReachyClient:
        pass

    ReachyMiniClient = _MissingReachyClient
    EyesClient = Any
    DaemonMotorBus = Any
    MotorGate = Any
    REACHY_MINI_PROFILE = None
    ConversationLoop = None

if _reachy_imported:
    from maipai_body.vision.detect import FiveLandmarkDetector
else:
    FiveLandmarkDetector = None


logger = logging.getLogger("maipai_body.app")


def _fake_selected(environ: Mapping[str, str] | None = None) -> bool:
    """Whether this process runs the fake body (``MAIPAI_BODY=fake``) instead of the Reachy Mini."""
    from maipai_bot_host.bodies.registry import selected

    return selected(environ).id == "fake"


def _no_hub_discovery(timeout_s: float = 5.0):
    """An explicit Home URL is the configured trust anchor: the fake body never browses the network for a hub."""
    return None


def _react_hook(tap, folder):
    """The recorded-moves reaction hook of the Reachy body (MOVES-01)."""
    from maipai_body.moves.react import build_react_hook

    return build_react_hook(tap, folder, os.environ)


# FACE-01's own model_id convention (home's lib/biometricPrints.ts's
# KNOWN_MODELS uses the identical string, matching on purpose - a
# print synced from the hub is refused by FaceGallery.add() unless
# this body's own model_id matches what the hub stamped it with).
_FACE_MODEL_ID = "sface-2021dec"

# G4's settings page: the SDK starts a FastAPI server bound to this URL
# only when custom_app_url is set. Port picked from the design-resolver's
# own worked example (2026-09-28) of what a parent would type - no
# stronger convention exists yet across the Reachy Mini app ecosystem.
SETTINGS_APP_URL = "http://127.0.0.1:8042"


def _app_version() -> str | None:
    """The installed `maipai-reachy-mini` version, or None when the package is not
    installed (a bare source checkout), which the spec's nullable
    `app_version` says the hub reads as "no version known"."""
    try:
        return importlib.metadata.version("maipai-reachy-mini")
    except importlib.metadata.PackageNotFoundError:
        return None


_NEUTRAL_POSE = HeadPose()
_NEUTRAL_ANTENNAS = AntennaPositions(left=0.0, right=0.0)
_NEUTRAL_DURATION_S = 1.0
_STOP_POLL_INTERVAL_S = 0.1

_STATE_STARTING = "starting"
_STATE_HOLDING_NEUTRAL = "holding_neutral"
_STATE_BODY_LOST = "body_lost"
_STATE_STOPPED = "stopped"
_STATE_WAITING_FOR_PAIRING = "waiting_for_pairing"
_STATE_CONVERSATION_LOOP = "conversation_loop"


def _sigint_handler(stop_event: threading.Event) -> Callable[[int, object], None]:
    """Return a handler that turns SIGINT into a normal stop_event.set()."""

    def handler(signum: int, frame: object) -> None:
        logger.info("SIGINT received")
        stop_event.set()

    return handler


def _log_state(state: str) -> None:
    logger.info("state: %s", state)


_SLEEP_AFTER_ENV = "MAIPAI_LINK_SLEEP_AFTER_MIN"


def _sleep_after_s(environ: Mapping[str, str] | None = None) -> float:
    """LINK-STATE-01's "after N minutes" setting, from the environment (no
    settings store exists yet). An unreadable or non-positive value falls
    back to the unmeasured default rather than disabling sleep."""
    environ = os.environ if environ is None else environ
    raw = environ.get(_SLEEP_AFTER_ENV)
    if raw is not None:
        try:
            minutes = float(raw)
        except ValueError:
            minutes = math.nan
        if math.isfinite(minutes) and minutes > 0:
            return minutes * 60.0
        logger.warning("ignoring %s=%r; using the default", _SLEEP_AFTER_ENV, raw)
    return DEFAULT_SLEEP_AFTER_MINUTES * 60.0


@dataclass
class LinkStack:
    """The hub link and the offline ladder over it, built together."""

    machine: LinkStateMachine
    link: LinkLifecycle
    offline: OfflineRungs
    supervisor: LinkSupervisor
    announcer: CodeAnnouncer


_LOCAL_COMMANDS_ENV = "MAIPAI_REACHY_LOCAL_COMMANDS"


class _BodyVolume:
    """The router's volume control. The body connects after the link stack is built, so the client is set then."""

    client: ReachyMiniClient | None = None

    def get_level(self) -> int:
        return self.client.get_output_volume()

    def set_level(self, level: int) -> None:
        self.client.set_output_volume(level)


@dataclass
class _LocalRungs(OfflineRungs):
    """The shared ladder, plus the handle that gives the command router this body's volume."""

    body_volume: _BodyVolume | None = None


def _build_command_recognizer(cache_dir: Path):
    from maipai_bot_host.speech.kws import (
        KeywordSpotterRecognizer,
        SherpaKeywordEngine,
        ensure_kws_model,
    )

    return KeywordSpotterRecognizer(SherpaKeywordEngine(ensure_kws_model(cache_dir)))


class _WithoutStopListening:
    """Drops "stop listening" when nothing on the robot can hear "listen again": with the hub
    away, the mute could not be lifted."""

    def __init__(self, inner) -> None:
        self._inner = inner

    @property
    def window_s(self) -> float:
        return self._inner.window_s

    def listen(self, capture, stop_event: threading.Event) -> str | None:
        heard = self._inner.listen(capture, stop_event)
        return None if heard in COMMAND_PHRASES[LocalCommand.STOP_LISTENING] else heard


def _attach_local_commands(
    offline: OfflineRungs,
    client: ReachyMiniClient,
    cache_dir: Path,
    *,
    environ: Mapping[str, str] | None = None,
) -> None:
    """Give rung 1 its keyword spotter. Does nothing unless the link stack built a router
    (MAIPAI_REACHY_LOCAL_COMMANDS=1); a spotter that cannot load leaves the status line."""
    if not isinstance(offline, _LocalRungs) or offline.body_volume is None:
        return
    environ = os.environ if environ is None else environ
    offline.body_volume.client = client
    try:
        recognizer = _build_command_recognizer(cache_dir)
    except Exception:
        logger.warning(
            "offline commands are off: the keyword spotter did not load. Install the host's "
            "'kws' extra and let Reachy reach MaiPai Home once to fetch the model, then restart.",
            exc_info=True,
        )
        return
    if environ.get("MAIPAI_BOT_UNMUTE_SPOTTER") != "1":
        recognizer = _WithoutStopListening(recognizer)
    offline.recognizer = recognizer


def _build_link_stack(
    store: PairingStore,
    client: HubLinkClient,
    *,
    discover: DiscoverHub,
    sleep_after_s: float,
    clock: Callable[[], float] = time.monotonic,
    wall_clock: Callable[[], float] = time.time,
    label: str = "Reachy Mini",
    pairing_secret_path: Path | None = None,
    extra_capabilities: list[str] | None = None,
    hub_url: str | None = None,
    environ: Mapping[str, str] | None = None,
) -> LinkStack:
    """LINK-STATE-01's wiring. Rung 1 (time, timer, volume, stop) is built only with
    MAIPAI_REACHY_LOCAL_COMMANDS=1: the keyword spotter's cost on the Compute Module is
    not measured. Off, a wake during an outage gets the acknowledgement and status line."""
    machine = LinkStateMachine(clock=clock, wall_clock=wall_clock, sleep_after_s=sleep_after_s)
    # G4b: the pairing code is spoken from the offline clips; the speaker is
    # attached once the body is up (`run_paired_body`).
    announcer = CodeAnnouncer()
    link = LinkLifecycle(
        store,
        client,
        discover=discover,
        observer=machine,
        address_walk=True,
        on_code=announcer,
        label=label,
        pairing_secret_path=pairing_secret_path,
        extra_capabilities=extra_capabilities,
        hub_url=hub_url,
    )
    announcer.current_code = lambda: link.state.code
    rung0 = Rung0Cues(machine=machine, clock=clock)
    offline: OfflineRungs = OfflineRungs(machine=machine, rung0=rung0, retry_link=link.reconnect_once)
    timers = None
    if (os.environ if environ is None else environ).get(_LOCAL_COMMANDS_ENV) == "1":
        timers, volume = LocalTimers(clock), _BodyVolume()
        router = CommandRouter(volume=volume, timers=timers, machine=machine, wall_clock=wall_clock)
        offline = _LocalRungs(
            machine=machine, rung0=rung0, retry_link=link.reconnect_once, router=router, body_volume=volume
        )
    supervisor = LinkSupervisor(
        machine=machine,
        reconnect=link.reconnect_once,
        clock=clock,
        rung0=rung0,
        timers=timers,
        on_timer_due=offline.timer_due,
    )
    return LinkStack(
        machine=machine,
        link=link,
        offline=offline,
        supervisor=supervisor,
        announcer=announcer,
    )


def _knock_hooks(
    offline: OfflineRungs | None,
) -> tuple[Callable[[], bool] | None, Callable[[], None] | None]:
    """KNOCK-01's two hooks: the robot sleeps in the ladder's `sleeping` phase,
    and a double knock is an immediate try at the hub (the supervisor's own
    sleeping cadence is minutes). None while there is no ladder."""
    if offline is None:
        return None, None

    def is_asleep() -> bool:
        return offline.machine.phase is LinkPhase.SLEEPING

    def wake() -> None:
        if offline.retry_link is not None:
            offline.retry_link()

    return is_asleep, wake


def _link_state_payload(link: LinkLifecycle, offline: OfflineRungs) -> dict:
    """The settings page's frame: pairing as before, plus the ladder's phase
    and its rung 2 status text (always visible, whatever can be spoken)."""
    state = link.state
    return {
        "paired": state.paired,
        "code": state.code,
        "hub_instance_id": state.hub_instance_id,
        "link": {
            "phase": offline.machine.phase.value,
            "status": offline.status_text(),
            "reply": offline.last_reply.text if offline.last_reply is not None else None,
        },
    }


def _clip_speaker(cache_dir: Path, playback: AudioPlayback) -> OfflineSpeaker | None:
    """The offline clip speaker, or None while the bundle is not released
    or not rendered (G4b): the ladder then cues the body and shows text."""
    try:
        return OfflineSpeaker(ensure_clip_bundle(cache_dir), playback)
    except (AssetUnavailable, ClipsUnavailable, ManifestError) as exc:
        logger.info("offline clips unavailable, the ladder stays silent: %s", exc)
        return None


def _hold_neutral(client: HeadActuator) -> None:
    """goto neutral, then hold - the floor `run_paired_body` starts
    from every time, whether it ends up waiting for pairing or (once
    paired) running the real conversation loop."""
    client.goto(
        pose=_NEUTRAL_POSE,
        antennas=_NEUTRAL_ANTENNAS,
        body_yaw=0.0,
        duration_s=_NEUTRAL_DURATION_S,
    )
    client.hold()


def _start_eyes() -> Indicator:
    """The Reachy Eyes, or a null indicator when they cannot be started. An
    absent board is not an error: the client reports ``connected=False`` and
    keeps looking; the body runs the same without it."""
    try:
        eyes = EyesClient()
        eyes.start()
        return eyes
    except Exception:
        logger.warning("the Reachy Eyes could not be started; running without them", exc_info=True)
        return NullIndicator()


def _attach_motor_safety(client: ReachyMiniClient, stop_event: threading.Event):
    """SETTLE-GATE and MOTOR-RECOVER-01: every head command goes through the gate,
    the watchdog compares what was asked with where the body is, and the process
    leaves the head at a safe rest when it stops (never asleep)."""
    bus = DaemonMotorBus.for_client(client)
    gate = MotorGate(client, bus)

    def offer(names: list[str]) -> None:
        logger.warning("motors %s are stuck; a reboot is offered and needs a yes", names)

    def repaired(record: dict) -> None:
        logger.warning("motor repair record: %s", record)

    health = MotorHealth(
        bus,
        commanded=lambda: gate.commanded,
        present=client.present_state,
        on_offer=offer,
        on_repair=repaired,
        after_step=gate.invalidate_checks,
    )

    def safe_exit_when_stopped() -> None:
        stop_event.wait()
        try:
            why = gate.safe_exit()
            if why:
                logger.info("safe exit skipped motion: %s", why)
        except Exception:
            logger.warning("safe exit failed", exc_info=True)

    service_threads.start(safe_exit_when_stopped, name="motor-safe-exit", stop=stop_event)
    return gate, health


def _attach_eyes(
    client: ReachyMiniClient, stop_event: threading.Event
) -> tuple[LiveCaptureTap, EyesDirector]:
    """EYES-02: the one tap every mic open and frame read goes through, and the
    director that turns its facts and the funnel's shown state into looks.
    Settings and age-band presence have no bot-side transport yet, so the
    tested providers deliberately return defaults and unknown presence."""
    indicator = _start_eyes()
    tap = LiveCaptureTap(client)
    director = EyesDirector(indicator, settings=_eyes_settings, presence=_eyes_presence)
    tap.subscribe(director.on_capture)

    def close_when_stopped() -> None:
        stop_event.wait()
        director.close()
        close = getattr(indicator, "close", None)
        if close is not None:
            close()

    service_threads.start(close_when_stopped, name="eyes-close", stop=stop_event)
    return tap, director

# The latest settings frame values the eyes and the host read (their own keys plus the household
# quiet hours); empty until the hub sends any, which parses to the declared defaults.
_EYES_VALUES: dict[str, object] = {}


def _host_values() -> dict[str, object]:
    """The robot.* values the host reads (speech delivery, rest times, battery warning): the hub's, while a hub sends them."""
    return dict(_EYES_VALUES)


def _eyes_settings():
    """The eyes' settings from the hub's settings frame; declared defaults before it."""
    from maipai_bot_host.indicator.settings import parse_settings

    return parse_settings(_EYES_VALUES)


def _eyes_presence():
    """Age-band presence is supplied by Home; unknown is the safe interim value."""
    return None


def _build_conversation_loop(
    client: ReachyMiniClient,
    session_cookie: str,
    base_url: str,
    cache_dir: Path,
    link: LinkLifecycle,
    stop_event: threading.Event,
    *,
    offline: OfflineRungs | None = None,
) -> ConversationLoop:
    """Real construction, once paired: everything G9's `ConversationLoop`
    needs, pointed at the paired hub and the local model cache.

    FACE-01's own gap (`docs/BACKLOG.md`): "real `FiveLandmarkDetector`/
    `SFaceEmbedder`/`FaceGallery` construction wherever the daemon
    actually boots the loop (nothing does yet)" - this is that
    wherever. Print sync starts here because this function creates the
    gallery it updates and already owns the live credentials reader.
    Model downloads (the wake-word front end, the
    wake phrase, SFace) happen here, synchronously, the first time a
    fresh install ever reaches a paired state.
    """
    from maipai_bot_host.link.assets import AssetSync

    asset_sync = [AssetSync(base_url, session_cookie)]
    asset_sync[0].sync(cache_dir)
    hub_credentials = _hub_credentials_reader(link, base_url)
    # From here every consumer gets the tap, never the bare client: it is how
    # the green live cue knows when the voice is leaving for the hub.
    gate, motor_health = _attach_motor_safety(client, stop_event)
    tap, director = _attach_eyes(gate, stop_event)
    wakeword_paths = ensure_wakeword_models(cache_dir)
    wake_engine = OpenWakeWordEngine(
        wake_phrase_model=wakeword_paths[WAKE_PHRASE.file],
        melspec_model=wakeword_paths[MELSPECTROGRAM.file],
        embedding_model=wakeword_paths[EMBEDDING.file],
    )
    audio_playback = AudioPlayback(tap)
    if offline is not None:
        offline.speaker = _clip_speaker(cache_dir, audio_playback)
        if offline.rung0 is not None:
            offline.rung0.attach(speaker=offline.speaker)
        _attach_local_commands(offline, client, cache_dir)
    gallery = FaceGallery(model_id=_FACE_MODEL_ID, model_sha256=SFACE.sha256)
    print_sync = PrintSync(gallery, hub_credentials, stop_event)
    # FACE-WATCH-01: the always-on watch, at the default `identify` until the
    # hub's settings_changed says otherwise (enrolled faces only: the gallery
    # holds no print for a guest, and each person's own level still applies).
    thermal_monitor = ThermalMonitor()
    vision_watch = VisionWatch(
        tap,
        FiveLandmarkDetector(),
        ensure_embedder(cache_dir),
        gallery,
        # THERMAL-01: the one governor sets the rate (2 Hz from 70 C), not a second thermometer.
        rate_hz=lambda: thermal_monitor.state.vision_hz,
    )
    is_asleep, wake_from_sleep = _knock_hooks(offline)
    offer_engine = _build_offer_engine(cache_dir, os.environ)
    # FOLLOWUP-01: the directory is the seam the hub's roster fills (age band and
    # `person.robot.follow_up` per person; `RosterPoller` below). Until a fetch
    # fills it, and again when it goes stale, every speaker is the child default
    # and the window stays closed, which is the safe direction.
    people = PeopleDirectory()
    follow_up = FollowUpPolicy(people)
    sleep = _build_sleep_auto(tap, vision_watch, os.environ)
    # HUM-95: `robot.gaze_interest` (off by default) makes the gaze look only at detected things; the body only performs it.
    gaze_interest = GazeInterest()
    expression_engine = ExpressionEngine(
        tap,
        REACHY_MINI_PROFILE,
        threaded=True,
        speech_rms_provider=audio_playback.recent_rms,
        state_feed_factory=lambda: tap.state_feed(frequency=50.0),
    )
    loop = ConversationLoop(
        client=tap,
        expression_engine=expression_engine,
        attention=_build_attention(expression_engine, os.environ, gaze_interest),
        nod_on_hold=True,             # HUM-33: a thinking pause nods; pauses are reported only with Smart Turn on
        touch_detector=_build_touch_detector(os.environ),
        sleep_auto=sleep.policy if sleep else None,
        luma_source=sleep.luma if sleep else None,
        quiet_hours=sleep.quiet.active if sleep else None,
        audio_capture=AudioCapture(tap),
        audio_playback=audio_playback,
        wake_scorer=WakeScorer(wake_engine, tap),
        stt_client=SttStreamClient(base_url, session_cookie),
        turn_client=TurnClient(base_url, session_cookie),
        tts_client=TtsPlaybackClient(base_url, session_cookie, audio_playback),
        hub_credentials=hub_credentials,
        vision_watch=vision_watch,
        # FOLLOW-GAZE-01: the candidate and landmark history live in commons;
        # an absent or non-boolean Home setting keeps the behavior off.
        follow_gaze=lambda: _host_values().get("robot.follow_gaze") is True,
        follow_up=follow_up,
        offline=offline,
        # MOVES-01: None unless MAIPAI_BOT_REACT_MOVES is set.
        react_hook=_react_hook(tap, cache_dir / "moves"),
        carry_gravity_compensation=REACHY_MINI_PROFILE.carry_gravity_compensation,
        capture_scope=tap.sending_to_hub,
        motor_health=motor_health,
        thermal=thermal_monitor,
        is_asleep=is_asleep,
        wake_from_sleep=wake_from_sleep,
        offer_engine=offer_engine,
        unmute_listener=_build_unmute_listener(cache_dir, os.environ),
        band_of=people.band_of,
        presence_entries=lambda: presence_entries_from(vision_watch.current(), people.band_of),
        # MOVE-SCENE-05: after a set down the loop runs this once on its own worker: one fresh
        # detection cycle of the watch (the tracks were just dropped). Reachy has no battery
        # and no screen, so the SELF-SCENE-02 ladder stays off (`battery_status` is omitted).
        face_search=vision_watch.step,
        power_warn_at=lambda: power_warn_at(_host_values()),
    )
    loop.subscribe_view(director.on_view)
    alarm = _build_alarm_controller(loop, audio_playback, offline, people, lambda m: _send(m))
    loop.set_alarm_word_handler(alarm.on_spoken)
    service_threads.start(_alarm_backstop, args=(alarm, stop_event), name="alarm-backstop", stop=stop_event)
    threading.Thread(target=print_sync.run, name="face-print-sync", daemon=True).start()
    # FOLLOWUP-01: the hub's roster fills `people` (refresh now, every 30 s, and
    # right after a command-channel drop); a stale roster clears to unknown.
    roster_poller = RosterPoller(people, hub_credentials, stop_event)
    service_threads.start(roster_poller.run, name="roster-poller", stop=stop_event)

    from maipai_bot_host.link.channel import CommandChannel

    def set_muted(payload: dict) -> dict:
        muted = payload.get("muted")
        if not isinstance(muted, bool):
            raise ValueError("mute command requires a boolean muted field")
        loop.set_muted(muted)
        return {"muted": muted}

    def refresh_assets(_payload: dict) -> None:
        cookie, current_url = hub_credentials()
        refreshed = AssetSync(current_url, cookie)
        refreshed.on_asset_changed(cache_dir)
        asset_sync[0] = refreshed

    def command_credentials() -> tuple[str, str]:
        cookie, current_url = hub_credentials()
        return current_url, cookie

    def apply_settings(payload: dict) -> None:
        values = payload.get("values")
        level = values.get("robot.camera.watch_level") if isinstance(values, dict) else None
        if level in ("off", "presence", "identify"):
            loop.set_watch_level(level)
        if isinstance(values, dict):
            _EYES_VALUES.update(values)
            alarm.apply_settings(values)
        if sleep is not None and isinstance(values, dict):
            sleep.apply_settings(values)
        if isinstance(values, dict):
            gaze_interest.apply_settings(values)
        seconds = values.get("robot.follow_up.seconds") if isinstance(values, dict) else None
        if isinstance(seconds, (int, float)) and not isinstance(seconds, bool):
            follow_up.set_seconds(seconds)

    command_channel = CommandChannel(
        base_url,
        session_cookie,
        credentials=command_credentials,
        settings_handler=apply_settings,
        time_handler=getattr(getattr(link.hub_client, "clock_sync", None), "observe_iso", None),
        on_drop=link.channel_lost,
        handlers={
            "mute": lambda _payload: set_muted({"muted": True}),
            "unmute": lambda _payload: set_muted({"muted": False}),
            "asset_changed": refresh_assets,
            "motor_reboot": motor_reboot_handler(loop),
            "offer": loop.offer.receive,
            "alarm": alarm.handle_command,
        },
    )
    loop.bind_offer_frames(command_channel.send_frame)

    def _send(message: dict) -> bool:
        return command_channel.send_frame(message)

    from maipai_bot_host.vision.live_view import LiveViewStreamer

    def post_live_frame(view_id: str, jpeg: bytes) -> int:
        import requests

        cookie, current_url = hub_credentials()
        response = requests.post(
            f"{current_url.rstrip('/')}/api/devices/me/stream/{view_id}",
            data=jpeg,
            headers={"Cookie": f"session={cookie}", "Content-Type": "image/jpeg"},
            timeout=(3, 5),
        )
        return response.status_code

    live_view = LiveViewStreamer(
        camera=tap,
        post_frame=post_live_frame,
        refusal=loop.live_view_refusal,
        connected=lambda: command_channel.connected,
    )
    command_channel.handlers["live_view_start"] = live_view.start
    command_channel.handlers["live_view_stop"] = live_view.stop
    command_channel.add_drop_listener(live_view.on_channel_drop)
    command_channel.add_drop_listener(roster_poller.poke)
    threading.Thread(
        target=command_channel.run,
        args=(stop_event,),
        name="robot-command-channel",
        daemon=True,
    ).start()
    return loop


def motor_reboot_handler(loop: Any) -> Callable[[dict], dict]:
    """The hub's `motor_reboot` (spec-v0.1.151): sent only after an adult said yes on the
    Devices card, and it reboots only the motors named. The ack carries the outcome and
    the next state frame shows what is still latched."""

    def handle(payload: dict) -> dict:
        motors = payload.get("motors")
        if (
            not isinstance(motors, list)
            or not motors
            or not all(isinstance(name, str) and name for name in motors)
        ):
            raise ValueError("motor_reboot requires a non-empty motors list of names")
        return loop.reboot_motors(motors)

    return handle


def _build_attention(engine: ExpressionEngine, env: Mapping[str, str], interest: object | None = None) -> object | None:
    """S-EXPR-04: our own gaze and idle layers instead of the daemon's tracker.
    Off unless MAIPAI_BOT_ATTENTION=1: every number in it is an UNMEASURED design
    default until the unit rows (M-R2) confirm them, so the daemon tracker stays
    the default."""
    if env.get("MAIPAI_BOT_ATTENTION") != "1":
        return None
    from maipai_bot_host.presence.attention import Attention

    return Attention(engine, clock=time.monotonic, interest=interest)  # type: ignore[arg-type]


@dataclass
class _SleepAuto:
    """SLEEP-AUTO-01's pieces, so `apply_settings` can reach the live policy."""

    policy: object
    luma: Callable[[], float | None]
    quiet: object

    def apply_settings(self, values: Mapping[str, object]) -> None:
        self.quiet.apply(values)  # type: ignore[attr-defined]
        auto = values.get("robot.sleep.auto")
        if isinstance(auto, bool):
            self.policy.auto_enabled = auto  # type: ignore[attr-defined]


def _build_sleep_auto(camera: object, vision_watch: VisionWatch, env: Mapping[str, str]):
    """SLEEP-AUTO-01: dark-and-quiet and quiet-hours sleep. Off unless
    MAIPAI_BOT_SLEEP_AUTO=1 (its thresholds are UNMEASURED). `robot.sleep.auto` and
    `household.quiet_hours.from`/`.to` are registry keys since spec-v0.1.151; the
    registry default for the first is on, so the policy starts enabled and a
    `settings_changed` only ever turns it off or back on."""
    if env.get("MAIPAI_BOT_SLEEP_AUTO") != "1":
        return None
    from maipai_bot_host.presence.sleep_auto import QuietHours, SleepAutoPolicy, luma_reader

    return _SleepAuto(
        policy=SleepAutoPolicy(auto_enabled=True),
        luma=luma_reader(camera, level=lambda: vision_watch.device_level),
        quiet=QuietHours(),
    )


def _build_touch_detector(env: Mapping[str, str]) -> object | None:
    """TOUCH-01: an antenna push acknowledges, or wakes a sleeping robot. Off unless
    MAIPAI_BOT_TOUCH=1: the thresholds are UNMEASURED until runbook rows T0 to T4."""
    if env.get("MAIPAI_BOT_TOUCH") != "1":
        return None
    from maipai_bot_host.presence.touch import AntennaTouchDetector

    return AntennaTouchDetector()


def _build_offer_engine(cache_dir: Path, env) -> object | None:
    """OFFER-01: the local spotter for the offer window, or None (offers are then
    refused with `no_spotter`). Off unless MAIPAI_BOT_OFFER_SPOTTER=1: the offer
    phrases' token file is not yet checked against the pinned model."""
    if env.get("MAIPAI_BOT_OFFER_SPOTTER") != "1":
        return None
    try:
        from maipai_bot_host.speech.kws import (
            OFFER_KEYWORDS_FILE,
            SherpaKeywordEngine,
            ensure_kws_model,
        )

        return SherpaKeywordEngine(ensure_kws_model(cache_dir), keywords_file=OFFER_KEYWORDS_FILE)
    except Exception:
        logger.warning("offer spotter unavailable; offers will be refused", exc_info=True)
        return None


def _build_unmute_listener(cache_dir: Path, env) -> object | None:
    """MUTE-LOCAL-01: the on-robot "listen again" spotter, or None (a hub mute can then
    only be lifted by the hub). Off unless MAIPAI_BOT_UNMUTE_SPOTTER=1: the phrase's
    token file is hand-tokenised and its CPU row is not measured."""
    if env.get("MAIPAI_BOT_UNMUTE_SPOTTER") != "1":
        return None
    try:
        from maipai_bot_host.speech.kws import (
            UNMUTE_KEYWORDS_FILE,
            SherpaKeywordEngine,
            UnmuteListener,
            ensure_kws_model,
        )

        engine = SherpaKeywordEngine(
            ensure_kws_model(cache_dir), keywords_file=UNMUTE_KEYWORDS_FILE
        )
        return UnmuteListener(engine)
    except Exception:
        logger.warning("unmute spotter unavailable; only the hub can unmute", exc_info=True)
        return None


class _AlarmSpeaker:
    """The alarm's `AlarmPlayer`: a fixed chime and bundle clips through the
    robot's own playback. It never synthesises; no bundle means chime only."""

    def __init__(self, playback: AudioPlayback, offline: OfflineRungs | None) -> None:
        self._playback = playback
        self._offline = offline

    def _speaker(self):
        return None if self._offline is None else self._offline.speaker

    def chime(self) -> None:
        rate = self._playback.output_samplerate()
        if rate:
            self._playback.push(chime_samples(rate))

    def clips(self, clip_ids) -> bool:
        speaker = self._speaker()
        if speaker is None or not speaker.can_say(list(clip_ids)):
            return False
        return bool(speaker.say(list(clip_ids)))

    def stop(self) -> None:
        self._playback.flush()


def _build_alarm_controller(
    loop: ConversationLoop,
    playback: AudioPlayback,
    offline: OfflineRungs | None,
    people: PeopleDirectory,
    send: Callable[[dict], bool],
) -> AlarmController:
    """ALARM-PLAY-01. No daemon volume seam exists on this body yet, so the
    floor is applied only where a `Volume` is injected (BACKLOG, open)."""
    from maipai_bot_host.speaker_evidence import effective_band

    def bundle():
        speaker = None if offline is None else offline.speaker
        return getattr(speaker, "bundle", None)

    def has(clip_id: str) -> bool:
        b = bundle()
        return b is not None and b.has(clip_id)

    def resolve(kind, area):
        b = bundle()
        return [] if b is None else alarm_clip_ids(b.manifest, has, kind, area)

    return AlarmController(
        player=_AlarmSpeaker(playback, offline),
        present=loop.set_safety_alarm,
        resolve_clips=resolve,
        child_clips=lambda: alarm_child_clip_ids(has),
        send_action=send,
        audience=lambda: loop.speaker_snapshot()[1],
        is_child=lambda entry: effective_band(entry, people.band_of)[0] == "child",
        evidence=lambda: loop.speaker_snapshot()[0],
    )


def _alarm_backstop(alarm: AlarmController, stop_event: threading.Event) -> None:
    while not stop_event.wait(1.0):
        try:
            alarm.tick()
        except Exception:
            logger.warning("alarm backstop failed", exc_info=True)


def _configured_hub_url() -> str:
    """The hub address: MAIPAI_HUB_URL, else `[home] url` in robot.toml (the fake body; the Reachy Mini finds its hub by itself)."""
    url = os.environ.get("MAIPAI_HUB_URL", "").strip()
    if url:
        return url
    try:
        from maipai_body.robot_config import load_config

        return load_config().home.url.strip()
    except Exception:
        return ""


def _start_wake_word_maker(backend) -> None:
    """The wake word maker's routes, only when it is switched on (nothing is imported otherwise)."""
    try:
        from maipai_body.robot_config import load_config

        cfg = load_config().packages.wake_word_maker
    except Exception:
        return
    if not cfg.enabled:
        return
    from pathlib import Path

    from maipai_packages.wake_word_maker import WakeStore, WakeWordMaker

    folder = Path(cfg.folder) if cfg.folder else _data_dir() / "wakeword"
    backend.wakeword = WakeWordMaker(WakeStore(folder))


def _start_interpreter(backend) -> None:
    """The interpreter's dashboard page, only when it is switched on (nothing is imported otherwise). The brain's handler is added by build_brain."""
    try:
        from maipai_body.robot_config import load_config

        config = load_config()
    except Exception:
        return
    if not config.packages.interpreter.enabled:
        return
    from maipai_packages.interpreter import configure

    backend.interpreter = configure(config)  # the same object the brain's handler reads


def _start_language_coach(backend) -> None:
    """The language coach's pages and routes, only when it is switched on (nothing is imported otherwise). The seed works with no model."""
    try:
        from maipai_body.robot_config import load_config

        config = load_config()
        cfg = config.packages.language_coach
    except Exception:
        return
    if not cfg.enabled:
        return
    from pathlib import Path

    from maipai_packages.language_coach import Coach

    try:
        from maipai_packages.chat_model import chat_function

        ask = chat_function(config.llm.url, getattr(config.llm, "model", "") or "", getattr(config.llm, "api_key_env", "") or "", temperature=0.8, timeout=60.0)
    except ValueError:
        ask = None  # no model yet: the seed works, and More cards says to choose a brain
    folder = Path(cfg.folder) if cfg.folder else _data_dir() / "language-coach"
    backend.language_coach = Coach(folder, ask)


def _lan_address() -> str:
    """This computer's address on the local network (the one a phone on the same Wi-Fi can reach)."""
    import socket

    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("192.0.2.1", 9))  # no packet is sent: this only picks the outgoing interface
        return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()


def _no_hub_configured() -> bool:
    """No Home to talk to: no hub URL is set.

    A host that is not told about a hub never browses the network for one and never
    pairs with whichever hub answers."""
    return not _configured_hub_url()



def _hub_credentials_reader(link: LinkLifecycle, base_url: str) -> Callable[[], tuple[str, str]]:
    """Build a live credentials reader that retains the last good URL."""
    last_known_good_url = [base_url]

    def read() -> tuple[str, str]:
        try:
            pairing = link.pairing_store.load()
        except Exception:
            logger.warning("failed to read hub pairing during credential refresh", exc_info=True)
        else:
            if pairing is not None:
                last_known_good_url[0] = pairing.base_url
        # The address that last answered wins over the stored one: a tailnet
        # answer is not persisted (the LAN address stays the pairing) but the
        # turn clients must still reach the hub where it answered.
        answered = getattr(link.hub_client, "active_base_url", None)
        return link.hub_client.session_cookie or "", answered or last_known_good_url[0]

    return read


def _has_stored_pairing(link: LinkLifecycle) -> bool:
    try:
        return link.pairing_store.load() is not None
    except Exception:
        logger.warning("could not read the stored pairing at boot", exc_info=True)
        return False


def _clock_synced(link: object) -> bool:
    """ROBOT-TIME-01: false until the first contact with the hub since boot."""
    sync = getattr(getattr(link, "hub_client", None), "clock_sync", None)
    return bool(getattr(sync, "synced", False)) if isinstance(sync, ClockSync) else False


def run_paired_body(
    client: ReachyMiniClient,
    link: LinkLifecycle,
    stop_event: threading.Event,
    *,
    cache_dir: Path,
    offline: OfflineRungs | None = None,
    supervisor: LinkSupervisor | None = None,
    announcer: CodeAnnouncer | None = None,
) -> None:
    """The real boot path: hold neutral until G4's link reports paired,
    then hand off to `ConversationLoop` for the rest of the process's
    life. Still holds neutral and honors `stop_event`/SIGINT within one
    second if pairing never happens - RM-03's own original scaffold
    contract, unchanged.

    Hub-facing speech clients are refreshed at turn boundaries from
    the link's live session cookie and pairing URL, so an in-flight
    turn keeps its original clients while the next turn picks up a
    rotated session.
    """
    _log_state(_STATE_STARTING)
    try:
        _hold_neutral(client)
        _log_state(_STATE_HOLDING_NEUTRAL)
        _log_state(_STATE_WAITING_FOR_PAIRING)
        if announcer is not None:
            # An unpaired robot has no hub to synthesize the code with: it
            # says it from the clips, so the speaker exists before pairing.
            threading.Thread(
                target=lambda: announcer.attach(_clip_speaker(cache_dir, AudioPlayback(client))),
                name="pairing-code-speaker",
                daemon=True,
            ).start()
        # A body that was paired before does not wait for the hub: the ladder
        # and the wake behavior run from boot, whether or not the first
        # redeem has succeeded (LINK-STATE-01). A body never paired still
        # waits for pairing, as before.
        boot_offline = offline is not None and _has_stored_pairing(link)
        paired = False
        while not stop_event.is_set():
            if link.state.paired or boot_offline:
                paired = True
                break
            stop_event.wait(_STOP_POLL_INTERVAL_S)
        if not paired:
            return

        if boot_offline:
            # The machine starts connected; with a stored pairing and no
            # redeem yet that is not true, so the outage state, the supervisor's
            # retries and the wake's offline path start now, not when the first
            # redeem finally fails (its walk can take many seconds).
            offline.machine.booted_without_contact("the hub has not answered since power-on")

        if supervisor is not None:
            threading.Thread(
                target=supervisor.run, args=(stop_event,), name="link-supervisor", daemon=True
            ).start()

        pairing = link.pairing_store.load()
        if pairing is None:
            # Paired per LinkLifecycle's in-memory state but the file
            # it just wrote is unreadable - report as body_lost's own
            # sibling rather than crash the process on a torn write.
            logger.error("link reports paired but the pairing record could not be read")
            return
        session_cookie = link.hub_client.session_cookie
        if not session_cookie and boot_offline:
            # The hub has not answered yet. The loop re-reads the live cookie
            # at its first turn boundary, so an empty one here is never used.
            session_cookie = ""
        elif not session_cookie:
            # Same shape as the unreadable-pairing-record case above: a
            # code review (2026-09-28) caught this silently falling
            # back to "" and building every hub client anyway, which
            # would only surface as an opaque 401 deep inside the first
            # real turn instead of a clear error right here.
            logger.error("link reports paired but has no session cookie")
            return

        hub_credentials = _hub_credentials_reader(link, pairing.base_url)
        loop_ready = threading.Event()
        loop_result: list[ConversationLoop] = []

        def state_snapshot() -> dict[str, object]:
            # `daemon_version` is the vendor SDK's version; `app_version`
            # is this app's own (`maipai-bot`), the one the hub compares
            # to a getmaipai/bot release (ROBOT-STATE-SPEC-02, G10-VERSION).
            versions = {
                "daemon_version": getattr(reachy_mini, "__version__", None),
                "app_version": _app_version(),
            }
            if not loop_ready.is_set() or not loop_result:
                return {
                    "activity": "starting",
                    "muted": False,
                    "tracking": False,
                    "clock_synced": _clock_synced(link),
                    "on_battery": None,
                    "battery_level": None,
                    **versions,
                }
            # SELF-SCENE-02: the loop's own battery fields (battery_level, charging,
            # low_power, on_battery) win over the unknown defaults when it reports them.
            return {
                "on_battery": None,
                "battery_level": None,
                **loop_result[0].snapshot(),
                "clock_synced": _clock_synced(link),
                **versions,
            }

        state_change_event = threading.Event()
        state_change_event.set()
        reporter = StateReporter(
            hub_credentials,
            stop_event,
            state_snapshot,
            state_change_event,
        )
        service_threads.start(reporter.run, name="robot-state-reporter", stop=stop_event)

        build_result: list[ConversationLoop | Exception] = []

        def build_loop() -> None:
            try:
                # Only passed when there is a ladder, so a body without one
                # builds the loop exactly as before.
                extra = {"offline": offline} if offline is not None else {}
                loop = _build_conversation_loop(
                    client, session_cookie, pairing.base_url, cache_dir, link, stop_event, **extra
                )
                loop_result.append(loop)
                loop_ready.set()
                state_change_event.set()
                build_result.append(loop)
            except Exception as exc:
                build_result.append(exc)

        try:
            build_thread = threading.Thread(
                target=build_loop, name="conversation-loop-build", daemon=True
            )
            build_thread.start()
            while build_thread.is_alive():
                if stop_event.wait(_STOP_POLL_INTERVAL_S):
                    logger.info(
                        "stop requested during model download; abandoning conversation loop build"
                    )
                    return
            build_thread.join()
            if isinstance(build_result[0], Exception):
                raise build_result[0]
            loop = build_result[0]
        except BodyLost:
            # A body that drops out during the build is the same outage as one
            # that drops out later: report it as body_lost, not as a plain build
            # failure, so the outer state log carries the right state.
            _log_state(_STATE_BODY_LOST)
            return
        except Exception:
            # A code review (2026-09-28) caught this uncaught: a
            # model-download failure (no network, GitHub briefly
            # unreachable, a corrupted partial download tripping
            # model_assets.py's checksum check) is a plain RuntimeError
            # subclass, not BodyLost, so it used to propagate out of
            # this function and crash the whole daemon process - on
            # every restart, for a fresh install with a flaky network,
            # until someone noticed and intervened by hand. Logged and
            # treated as "couldn't reach conversational state," the
            # same as the two branches above, not a crash.
            logger.exception("failed to build the conversation loop")
            return
        _log_state(_STATE_CONVERSATION_LOOP)
        loop.run(stop_event)
    except BodyLost:
        _log_state(_STATE_BODY_LOST)
    finally:
        _log_state(_STATE_STOPPED)
        service_threads.stop_all(timeout=1.0)


def _start_coding_companion():
    """The coding companion's local status endpoint, only when it is switched on (nothing is imported or opened otherwise).

    A posted state is kept for the spoken "what is my coding agent doing"; this body wires no light or tone to it yet."""
    try:
        from maipai_body.robot_config import load_config

        cfg = load_config().packages.coding_companion
        if not cfg.enabled:
            return None
        from maipai_packages.coding_companion import shared_status
        from maipai_packages.coding_companion.server import (
            AgentAuth,
            AgentServer,
            default_token_path,
        )

        shared_status().show_request_text = cfg.show_request_text
        auth = AgentAuth(default_token_path(_data_dir()))
        server = AgentServer(shared_status(), auth, present=lambda view: None, port=cfg.port)
        server.start()
        return server
    except Exception:
        logger.warning(
            "the coding companion did not start, so agent states are not received; check port under"
            " [packages.coding_companion] in robot.toml and restart the host",
            exc_info=True,
        )
        return None


class _Services:
    """What the host runs beside the robot's own loop: the watchdog, the health document, the settings page and,
    when switched on, the coding companion's endpoint."""

    def __init__(self, supervisor: Any, settings_server: Any, coding_server: Any = None) -> None:
        self.supervisor = supervisor
        self.settings_server = settings_server
        self.coding_server = coding_server

    def stop(self) -> None:
        self.supervisor.stop()  # stopping the host on purpose is not a failure: nothing is restarted from here on
        service_threads.SUPERVISOR = None
        _RUNTIME.clear()
        if self.settings_server is not None:
            self.settings_server.stop()
        if self.coding_server is not None:
            self.coding_server.stop()


_RUNTIME: dict[str, Any] = {}  # the watchdog, the start time and the stop event of the running host


def _wire_brain_page(backend) -> None:
    """The Brain page and the first-run page (brain_setup): the ways to get a brain; starts the local model server when it is the brain."""
    from maipai_bot_host.brain_setup.controller import BrainSetup
    from maipai_bot_host.config import example_config_path

    setup = BrainSetup(example_config_path(), _data_dir() / "local-stack")
    backend.brain_setup = setup
    if setup.start_if_enabled():
        logger.info("The local model server is running on this computer.")
        supervisor = service_threads.SUPERVISOR
        if supervisor is not None:  # watched like every other part: it is restarted if it dies, and reported if it keeps failing
            from maipai_bot_host.supervisor import Worker as _ModelWorker

            class _ModelHandle:
                @staticmethod
                def is_alive() -> bool:
                    return setup.llama.running()

            def restart_model():
                if not setup.start_if_enabled():
                    raise RuntimeError("the local model server did not start")
                return _ModelHandle()

            worker = supervisor.add(
                _ModelWorker(
                    "local model",
                    restart_model,
                    plain="the local model",
                    advice="Open the AI page and press Install again, or pick the small model. Then run `reachy-mini service logs`.",
                ),
                start_now=False,
            )
            worker.handle = _ModelHandle()
            worker.state, worker.last_start, worker.last_beat = "ok", time.monotonic(), time.monotonic()
            worker.kill = setup.llama.stop  # the chaos hook: the model server stops; the watchdog starts it again
    elif setup.needs_choice():
        logger.info("No brain is set yet. Open the settings page on this computer at /brain to choose one.")


def _start_settings_page(robot: Callable[[], dict[str, Any]], connected: Callable[[], bool], seen: Callable[[], float | None]):
    """Serve the settings page from the live host (loopback unless ``[settings] lan`` is on; port 0 turns it off).

    ``robot()`` describes the robot for the page, ``connected()`` says whether it answers and ``seen()`` when it was last heard."""
    from maipai_bot_host import identity
    from maipai_bot_host.settings_server import SettingsServer

    from maipai_body.settings_page import SettingsBackend

    who = identity.current()
    try:
        port = int(os.environ.get(who.settings_port_env, str(who.settings_port_default)))
    except ValueError:
        logger.warning("%s is not a port number; settings page is off", who.settings_port_env)
        return None
    if port == 0:
        return None
    lan, language = False, "en"
    try:
        from maipai_body.robot_config import load_config

        config = load_config()
        lan, language = config.settings.lan, config.home.language
    except Exception:
        logger.warning("robot.toml could not be read; the settings page uses its defaults", exc_info=True)
    backend = SettingsBackend(robot=robot, host_address=f"127.0.0.1:{port}", language=language)
    auth = None
    if lan:
        from maipai_bot_host.local_guard import SettingsAuth

        auth = SettingsAuth(_data_dir() / "settings-token")
    bind = "0.0.0.0" if lan else "127.0.0.1"
    try:
        server = SettingsServer(backend, bind, port, auth=auth)
    except OSError:
        logger.warning("settings page port %d is in use; set %s to a free port", port, who.settings_port_env)
        return None
    from maipai_body.reachy_dashboard.wiring import wire_settings_backend

    wire_settings_backend(backend, robot=robot, connected=connected, seen=seen, lan=lan, port=port, auth=auth)
    supervisor = _RUNTIME.get("supervisor")
    server.start()
    logger.info("Reachy Mini settings page on http://127.0.0.1:%d/settings", server.port)
    if sys.stderr.isatty():  # run by hand in a terminal: say once what is running and what to do next (a service logs to its file instead)
        print(
            f"MaiPai host is running.\n  Choose your AI: open http://127.0.0.1:{server.port}/brain in a browser on this computer.\n"
            "  Stop the host with Ctrl+C.",
            file=sys.stderr,
            flush=True,
        )
    if supervisor is not None:
        from maipai_bot_host.supervisor import Worker

        holder = {"server": server}

        def restart_settings_page():
            try:
                holder["server"].stop()
            except Exception:
                pass
            holder["server"] = SettingsServer(backend, bind, port, auth=auth)
            holder["server"].start()
            return holder["server"]._thread

        worker = supervisor.add(
            Worker(
                "settings page",
                restart_settings_page,
                plain="the settings page",
                advice="Open the settings page again in a minute. If it does not come back, run `reachy-mini service logs`.",
            ),
            start_now=False,
        )
        worker.handle = server._thread
        worker.kill = lambda: holder["server"].shutdown()  # the chaos hook: the serving loop ends; the watchdog starts the server again
    return server


def _start_services(
    stop_event: threading.Event,
    robot: Callable[[], dict[str, Any]],
    connected: Callable[[], bool],
    seen: Callable[[], float | None],
) -> _Services:
    """Start the watchdog and the settings page. Both bodies run these the same way."""
    from maipai_bot_host.chaos import start_from_environment
    from maipai_bot_host.supervisor import Supervisor

    supervisor = Supervisor()
    _RUNTIME.update(supervisor=supervisor, started=time.time(), stop=stop_event)
    service_threads.SUPERVISOR = supervisor  # every service thread is now watched and restarted when it dies
    supervisor.start()
    start_from_environment(supervisor)  # a no-op unless MAIPAI_CHAOS is set (tests only)
    return _Services(supervisor, _start_settings_page(robot, connected, seen), _start_coding_companion())


def _run_fake_host(stop_event: threading.Event | None = None) -> None:
    """The host over the recorded fake body (``bodies/fake``): the hub link when a hub is set, the health document and the settings
    page. No daemon, no hardware, no audio: it is for development, tests and looking at the settings page."""
    from maipai_bot_host.logging_setup import configure_logging

    from maipai_body.bodies.fake import FakeBody

    configure_logging(True)
    stop_event = stop_event or threading.Event()
    previous_handler = signal.getsignal(signal.SIGINT)
    on_main_thread = threading.current_thread() is threading.main_thread()
    if on_main_thread:
        signal.signal(signal.SIGINT, _sigint_handler(stop_event))
    body = FakeBody()
    body.robot.connection.connect()
    store = PairingStore(_default_pairing_path())
    stack = _build_link_stack(
        store,
        HubLinkClient(store, clock_sync=ClockSync(_clock_setter(True)), discover=_no_hub_discovery),
        discover=_no_hub_discovery,
        sleep_after_s=_sleep_after_s(),
        label=os.environ.get("MAIPAI_BOT_LABEL", "Reachy Mini"),
        hub_url=_configured_hub_url() or None,
    )
    started = time.time()
    card = {"id": "reachy-mini-fake", "name": "Reachy Mini (fake body)", "body": body.profile.id}

    def up() -> bool:
        return body.robot.connection.state == "up"

    services = _start_services(stop_event, robot=lambda: {**card, "connected": up()}, connected=up, seen=lambda: started)
    link_thread = None
    try:
        if _no_hub_configured():
            logger.info("no hub URL is set: the hub link, command channel and check-in are off")
        else:
            link_thread = threading.Thread(target=stack.link.run, args=(stop_event,), name="hub-link", daemon=True)
            link_thread.start()
            threading.Thread(target=stack.supervisor.run, args=(stop_event,), name="link-supervisor", daemon=True).start()
        logger.info("fake body: %s is up; waiting for stop", body.profile.id)
        stop_event.wait()
    finally:
        services.stop()
        if link_thread is not None:
            link_thread.join(timeout=5.0)
        if on_main_thread:
            signal.signal(signal.SIGINT, previous_handler)


def _clock_setter(fake: bool):
    """The fake body never sets its host computer's clock and never runs sudo."""
    return None if fake else system_clock_setter()


class MaiPaiBody(ReachyMiniApp):
    """The MaiPai body, run by the daemon as its one app."""

    custom_app_url: str | None = SETTINGS_APP_URL

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        store = PairingStore(_default_pairing_path())
        from maipai_bot_host.logging_setup import configure_logging

        configure_logging(False)
        self._stack = _build_link_stack(
            store,
            HubLinkClient(store, clock_sync=ClockSync(_clock_setter(False)), discover=discover_hub),
            discover=discover_hub,
            sleep_after_s=_sleep_after_s(),
            label=os.environ.get("MAIPAI_BOT_LABEL", "Reachy Mini"),
        )
        self.link = self._stack.link
        # The base class only wires static files + index.html; the
        # settings page's own JS polls this for live pairing state.
        if self.settings_app is not None:

            @self.settings_app.get("/api/state")
            async def link_state() -> dict:
                return _link_state_payload(self.link, self._stack.offline)

    def run(self, reachy_mini: ReachyMini, stop_event: threading.Event) -> None:
        """Run the body: install the SIGINT handler, start the hub link
        on its own thread, then hold neutral until paired and run the
        real conversation loop for the rest of the process's life."""
        previous_handler = signal.getsignal(signal.SIGINT)
        signal.signal(signal.SIGINT, _sigint_handler(stop_event))
        link_thread = threading.Thread(
            target=self.link.run, args=(stop_event,), name="hub-link", daemon=True
        )
        link_thread.start()
        started = time.time()
        services = None
        try:
            client = ReachyMiniClient(REACHY_MINI_PROFILE, reachy=reachy_mini)
            try:
                services = _start_services(
                    stop_event,
                    robot=lambda: {"id": "reachy-mini", "name": "Reachy Mini", "body": REACHY_MINI_PROFILE.id, "connected": True},
                    connected=lambda: not stop_event.is_set(),
                    seen=lambda: started,
                )
            except Exception:
                logger.warning("the settings page and health document did not start; the robot runs without them", exc_info=True)
            run_paired_body(
                client,
                self.link,
                stop_event,
                cache_dir=_default_models_cache_dir(),
                offline=self._stack.offline,
                supervisor=self._stack.supervisor,
                announcer=self._stack.announcer,
            )
        finally:
            signal.signal(signal.SIGINT, previous_handler)
            link_thread.join(timeout=5.0)
            if services is not None:
                services.stop()


def main() -> None:
    """``python -m maipai_body.app``: the daemon starts an installed app by running its entry point's module this way in its own
    subprocess (never by importing the class directly), so this is the thing that actually runs. ``MAIPAI_BODY=fake`` runs the fake body."""
    try:
        if _fake_selected():
            _run_fake_host()
            return
        app = MaiPaiBody()
        try:
            app.wrapped_run()
        except KeyboardInterrupt:
            app.stop()
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        # A port the host needs is taken: say so in plain words instead of a traceback (most often a second copy of the host is already running).
        print(
            f"The host could not start: {error.strerror or 'a port is already in use'}.\n"
            "  Another copy of the host may already be running (check with `reachy-mini status`), or another program uses that port.\n"
            "  Stop the other one, or set a free port with MAIPAI_REACHY_MINI_SETTINGS_PORT, then run `reachy-mini run` again.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()

