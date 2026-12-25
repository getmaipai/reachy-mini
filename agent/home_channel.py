"""The command channel a robot opens to MaiPai Home: /api/devices/me/events. The channel itself is commons
(maipai_bot_host.link.channel.CommandChannel); this file is Reachy's seam: its sign-in, its address and what an ack says.

Home pushes typed commands here (an offer to say something, a setting change, a volume change). The robot
acknowledges each one, answers Home's heartbeat, and hands the command to the agent. It reconnects with a
growing wait, and tells Home the id of the last command it handled so nothing is sent twice. Home keeps a
command until it is acknowledged, so a robot that was off hears it when it comes back.
"""
import threading

from maipai_bot_host.link.channel import CommandChannel

PATH = "/api/devices/me/events"
HEARTBEAT_S = 20.0
BACKOFF_S = (2.0, 5.0, 15.0, 30.0)   # starting values, unmeasured


def channel_url(base):
    """The channel socket behind Home's address: http becomes ws, https becomes wss."""
    scheme, _, rest = base.rstrip("/").partition("://")
    return {"http": "ws", "https": "wss"}.get(scheme.lower(), scheme.lower()) + "://" + rest.split("/", 1)[0] + PATH


def channel_for(ports):
    return channel_url(ports.base_for("control"))


class ChannelSession:
    """The channel's own sign-in. The voice client signs in inside its own process (home_client.py), so the agent process
    cannot borrow that cookie: it trades the saved device token for its own, the same way."""

    def __init__(self, base=None):
        import home_pair
        self._pair = home_pair
        import home_ports
        self.base = (base or home_pair.home_url()).rstrip("/")
        self.ports = home_ports.HomePorts(self.base)   # the channel and the reporter pick their role's port from it
        self.cookie = None

    def sign_in(self):
        self.cookie = self._pair.session_cookie(self.base, self._pair.read_token())
        return self.cookie


# What an ack may carry back from a spoken command (`said` or `refused:<reason>` and three checks); anything else is dropped.
_ACK_FLAGS = ("heard_by_someone", "self_voice", "replay_suspect")
# Commons answers these two kinds itself; this robot's agent handles them, so they are handed to it like every other kind.
_AGENT_KINDS = ("time", "settings_changed")


def _ack_fields(answer):
    fields = {}
    if isinstance(answer, dict):
        if isinstance(answer.get("result"), str):
            fields["result"] = answer["result"][:40]
        fields.update({key: answer[key] for key in _ACK_FLAGS if isinstance(answer.get(key), bool)})
    return fields


def _base_of(url):
    """The http address behind a channel socket address (ws becomes http, wss becomes https; the path goes)."""
    scheme, _, rest = url.partition("://")
    return {"ws": "http", "wss": "https"}.get(scheme.lower(), scheme.lower()) + "://" + rest.split("/", 1)[0]


class HomeChannel:
    """Starts the shared command channel on its own thread. `voice` is a ChannelSession (or the voice client): it holds the sign-in."""

    def __init__(self, voice, on_command, log=print, url=None, heartbeat_s=HEARTBEAT_S, backoff=BACKOFF_S):
        self.voice = voice
        self.on_command = on_command
        self.log = log
        self.url = url or channel_for(voice.ports)
        self.heartbeat_s = heartbeat_s
        self.backoff = backoff
        self._stop = threading.Event()
        control = voice.ports.base_for("control")
        self._channel = CommandChannel(
            _base_of(self.url), "",
            handlers={kind: (lambda payload, kind=kind: self._handle(kind, payload)) for kind in _AGENT_KINDS},
            default_handler=self._handle,
            ack_fields=_ack_fields,
            ack_on_error=True,       # a command the agent cannot use never closes the channel and is still acknowledged
            credentials=lambda: (_base_of(self.url), self.voice.cookie or self.voice.sign_in()),
            header_hook=lambda headers: {**headers, "Cookie": self.voice.cookie, "Origin": control},
            ssl_context=self._trust(),
            heartbeat_s=heartbeat_s,
            reconnect_delay_s=backoff[0],
            on_auth_failure=self._sign_in_again,
        )

    def _trust(self):
        if not self.url.startswith("wss:"):
            return None
        import home_pair
        return home_pair.ssl_context()      # the household certificate, as the voice client does

    def _handle(self, kind, payload):
        try:
            return self.on_command(str(kind), payload or {})
        except Exception as exc:
            self.log(f"Home channel: command {kind} failed: {exc}")
            return None

    def _sign_in_again(self):
        self.voice.cookie = None        # the sign-in ran out: sign in again

    @property
    def connected(self):
        return self._channel.connected

    @property
    def last_id(self):
        return self._channel.last_event_id

    def send(self, frame):
        """One frame up the channel (an alarm acknowledgement). False when the channel is down."""
        return bool(self._channel.send_frame(frame))

    def start(self):
        threading.Thread(target=self._channel.run, args=(self._stop,), daemon=True, name="home-channel").start()

    def stop(self):
        self._stop.set()
