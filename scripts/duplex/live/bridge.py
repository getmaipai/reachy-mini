#!/usr/bin/env python3
# Intent: Thin Reachy client for Home duplex voice: robot audio over ssh, one websocket to Home, played position reported.
"""The robot half of a full duplex conversation. Home owns speech recognition, the model and the talk-over policy; this file only moves audio."""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import link

RATE = link.RATE
BLOCK_MS = link.BLOCK_MS
FRAMES = link.FRAMES
PLAYBACK_BYTES = link.PLAYBACK_BYTES
REPORT_MS = 100
SETTLE_S = 0.3
ENDPOINT = 'reachy'
DEFAULT_PORT = 8765
DEFAULT_PATH = '/api/voice/duplex'
TOKEN_ENV = 'DUPLEX_TOKEN'
USER_ENV = 'DUPLEX_USER'
PASSWORD_ENV = 'DUPLEX_PASSWORD'
COOKIE_ENV = 'DUPLEX_COOKIE'


def duplex_url() -> str:
    """Where Home listens: DUPLEX_URL wins, else DUPLEX_HOST and DUPLEX_PORT build the local default."""
    value = os.environ.get('DUPLEX_URL', '').strip()
    if value:
        return value
    host = os.environ.get('DUPLEX_HOST', '').strip() or '127.0.0.1'
    port = os.environ.get('DUPLEX_PORT', '').strip() or str(DEFAULT_PORT)
    return f'ws://{host}:{port}{DEFAULT_PATH}'


def origin_of(url: str) -> str:
    """The http origin behind a websocket url: ws becomes http, wss becomes https, path dropped."""
    scheme, _, rest = url.partition('://')
    authority = rest.split('/', 1)[0]
    return {'ws': 'http', 'wss': 'https'}.get(scheme.lower(), scheme.lower()) + f'://{authority}'


def handshake_headers(url: str | None = None) -> dict[str, str]:
    """Auth for the opening handshake, taken from the environment and never printed."""
    headers: dict[str, str] = {}
    cookie = os.environ.get(COOKIE_ENV, '').strip()
    if cookie:
        headers['Cookie'] = cookie
        headers['Origin'] = origin_of(url or duplex_url())
    token = os.environ.get(TOKEN_ENV, '').strip()
    if token:
        scheme = token.split(' ', 1)[0].lower() if ' ' in token else ''
        headers['Authorization'] = token if scheme in ('bearer', 'basic') else f'Bearer {token}'
        return headers
    user = os.environ.get(USER_ENV, '').strip()
    if user:
        import base64
        pair = base64.b64encode(f'{user}:{os.environ.get(PASSWORD_ENV, "")}'.encode()).decode()
        headers['Authorization'] = f'Basic {pair}'
    return headers


def hello(device: str | None = None) -> dict:
    """The first client message: which endpoint this is and what hardware it runs on."""
    return {'type': 'hello', 'endpoint': ENDPOINT, 'device': device or default_device()}


def default_device() -> str:
    """A stable name for this robot, so Home can tell two endpoints apart."""
    try:
        return Path('/etc/machine-id').read_text().strip()[:12] or 'reachy'
    except OSError:
        return 'reachy'


def played_report(generation: int, ms: float) -> dict:
    """One played-position report: how much of this generation reached the speaker."""
    return {'type': 'played', 'generation': generation, 'ms': max(0, round(ms))}


def encode(samples) -> bytes:
    """Float samples in, PCM s16le out, the wire format both directions use."""
    return (np.clip(np.asarray(samples, dtype='float32'), -1, 1) * 32767).astype('<i2').tobytes()


def decode(payload: bytes):
    """PCM s16le in, float samples out, ready for the pacer."""
    return np.frombuffer(payload, '<i2').astype('float32') / 32768


def fade(chunk, fade_ms: int, offset: int = 0):
    """Linear gain from one down to zero across the first `fade_ms` of the queued audio."""
    span = np.asarray(chunk, dtype='float32')
    steps = int(fade_ms * RATE / 1000)
    if steps <= 0 or not span.size:
        return span
    ramp = np.clip((np.arange(span.size, dtype='float32') - offset) / steps, 0, 1)
    return span * (1 - ramp)


@dataclass
class Speaker:
    """Queued reply audio plus the played position, so a flush lands inside one buffer."""

    pacer: object = None
    generation: int = 0
    pending: list = field(default_factory=list)

    def __post_init__(self):
        self.pacer = self.pacer or link.Pacer()

    def start(self, generation: int) -> None:
        """A new generation begins here: forget the previous reply and its clock."""
        self.generation = generation
        self.pending.clear()
        self.pacer.reset()

    def push(self, payload: bytes) -> None:
        self.pending.append(decode(payload))

    @property
    def queued_samples(self) -> int:
        return int(sum(block.size for block in self.pending))

    def position_ms(self) -> float:
        return self.pacer.played_seconds() * 1000

    def drain(self, process) -> int:
        """Write every queued block on the Mac clock and return how many frames went out."""
        frames = 0
        while self.pending:
            block = self.pending.pop(0)
            self.pacer.feed(process, block)
            frames += block.size
        return frames

    def flush(self, process, fade_ms: int = 120) -> dict:
        """Fade the queued tail to silence, drop it, and report what was played."""
        offset = 0
        for block in self.pending:
            self.pacer.feed(process, fade(block, fade_ms, offset))
            offset += block.size
        self.pending.clear()
        return played_report(self.generation, self.position_ms())


def read_json(message) -> dict | None:
    """Parse one text message; anything else is reported, never swallowed."""
    if isinstance(message, (bytes, bytearray)):
        message = message.decode('utf-8', 'replace')
    try:
        parsed = json.loads(message)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def show(kind: str, payload: dict) -> None:
    """One JSON line per transcript or state message, so a run can be read afterwards."""
    print(json.dumps({'event': kind, **payload}), flush=True)


async def open_socket(url: str | None = None):
    """One websocket to Home, with whatever auth the environment carries."""
    from websockets.asyncio.client import connect
    target = url or duplex_url()
    return await connect(target, additional_headers=handshake_headers(target), compression=None)


async def pump_microphone(capture, socket, channel: int = link.MIC_CHANNEL, blocks: int | None = None) -> int:
    """Send 20 ms microphone blocks, so Home hears the room while it speaks."""
    sent = 0
    while blocks is None or sent < blocks:
        await socket.send(link.mono(link.read_frames(capture), channel=channel))
        sent += 1
    return sent


async def report_position(speaker: Speaker, socket) -> int:
    """Tell Home how far the reply got, five times a second."""
    sent = 0
    while True:
        await socket.send(json.dumps(played_report(speaker.generation, speaker.position_ms())))
        sent += 1
        await asyncio.sleep(REPORT_MS / 1000)


async def serve(socket, speaker: Speaker, playback) -> None:
    """Apply everything Home sends: audio into the queue, flushes, transcripts and states."""
    async for message in socket:
        if isinstance(message, (bytes, bytearray)):
            speaker.push(bytes(message))
            speaker.drain(playback)
            continue
        payload = read_json(message)
        if payload is None:
            show('text', {'text': message if isinstance(message, str) else repr(message)})
            continue
        kind = str(payload.get('type', 'message'))
        if kind == 'audio':
            speaker.start(int(payload.get('generation', speaker.generation + 1)))
        elif kind == 'flush':
            show('flush', speaker.flush(playback, int(payload.get('fade_ms', 120))))
        elif kind in ('transcript', 'state'):
            show(kind, payload)
        else:
            show(kind, payload)


async def run(host: str | None = None, url: str | None = None, device: str | None = None,
              blocks: int | None = None) -> dict:
    """Set the robot up, hold the session until the socket closes, then hand it back."""
    session = link.setup(host)
    capture = link.open_capture(session.host)
    playback = link.open_playback(session.host)
    summary: dict = {'setup': session.results, 'restored': None, 'blocks': 0}
    try:
        socket = await open_socket(url)
        speaker = Speaker(pacer=link.Pacer())
        await socket.send(json.dumps(hello(device)))
        reader = asyncio.create_task(serve(socket, speaker, playback))
        reporter = asyncio.create_task(report_position(speaker, socket))
        ticker = asyncio.create_task(pump_microphone(capture, socket, blocks=blocks))
        if blocks is None:
            done, _pending = await asyncio.wait({reader, reporter, ticker},
                                                return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        else:
            summary['blocks'] = await ticker
            # Let the last Home messages land before the session ends.
            await asyncio.sleep(SETTLE_S)
        for task in (reader, reporter, ticker):
            if not task.done():
                task.cancel()
        await asyncio.gather(reader, reporter, ticker, return_exceptions=True)
        await socket.close()
    finally:
        link.close(capture, playback)
        summary['restored'] = link.restore(session)
    return summary


def main(argv: list[str]) -> int:
    """Run the bridge until Ctrl-C or the socket closes; restore the robot either way."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default=None, help='ssh target for the robot audio devices')
    parser.add_argument('--url', default=None, help=f'Home duplex websocket, defaults to {duplex_url()}')
    parser.add_argument('--device', default=None, help='device name sent in hello')
    parser.add_argument('--blocks', type=int, default=None, help='stop after this many microphone blocks')
    args = parser.parse_args(argv)
    try:
        summary = asyncio.run(run(args.host, args.url, args.device, args.blocks))
    except KeyboardInterrupt:
        summary = {'interrupted': True}
    print(json.dumps(summary), flush=True)
    return 0


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(main(sys.argv[1:]))