#!/usr/bin/env python3
# Intent: Robot audio over ssh, so the Mac can be the temporary brain without touching the robot install.
"""Capture from the processed mic and pace playback from the Mac, both through one ssh host."""
from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

RATE = 16000
CAPTURE_CHANNELS = 2
MIC_CHANNEL = 1
BLOCK_MS = 20
FRAMES = RATE * BLOCK_MS // 1000
CAPTURE_BYTES = FRAMES * CAPTURE_CHANNELS * 2
PLAYBACK_BYTES = FRAMES * 2 * 2
BUFFER_MS = 100
DEFAULT_HOST = 'pollen@reachy-mini.local'
LOCK_PATH = '/tmp/maipai-agent.lock'
AGENT_PYTHON = '^/home/pollen/maipai-agent/.venv/bin/python'
API_BASE = 'http://localhost:8000'
CAPTURE_COMMAND = f'arecord -q -D reachymini_audio_src -f S16_LE -r {RATE} -c {CAPTURE_CHANNELS} -t raw'
PLAYBACK_COMMAND = (f'aplay -q -D reachymini_audio_sink -f S16_LE -r {RATE} -c 2 -t raw '
                    f'--buffer-time={BUFFER_MS*1000}')


def ssh_key() -> str:
    """The identity file for the robot, named by AGENT_SSH_KEY."""
    value = os.environ.get('AGENT_SSH_KEY', '').strip()
    if not value:
        raise RuntimeError(
            'AGENT_SSH_KEY is not set; point it at the robot key with '
            'export AGENT_SSH_KEY=$HOME/.ssh/id_ed25519 and retry')
    path = Path(value).expanduser()
    if not path.is_file():
        raise RuntimeError(f'{path} is not a readable key file; check AGENT_SSH_KEY and retry')
    return str(path)


def ssh_argv(command: str, host: str | None = None) -> list[str]:
    return ['ssh', '-i', ssh_key(), '-o', 'BatchMode=yes', '-o', 'ServerAliveInterval=15',
            host or DEFAULT_HOST, command]


def open_capture(host: str | None = None):
    """One long-lived arecord on the robot, stereo raw at 16 kHz."""
    return subprocess.Popen(ssh_argv(CAPTURE_COMMAND, host), stdout=subprocess.PIPE)


def open_playback(host: str | None = None):
    """One long-lived aplay on the robot, stereo raw with a 100 ms buffer."""
    return subprocess.Popen(ssh_argv(PLAYBACK_COMMAND, host), stdin=subprocess.PIPE)


def read_frames(process, frames: int = FRAMES) -> bytes:
    """Read exactly `frames` interleaved stereo frames, zero padded when the pipe is short."""
    want = frames * CAPTURE_CHANNELS * 2
    data = process.stdout.read(want)
    if len(data) < want:
        if process.poll() is not None:
            raise RuntimeError(
                f'arecord stopped after {len(data)} bytes; check reachymini_audio_src on the robot '
                'and retry')
        data += b'\x00' * (want - len(data))
    return data


def mono(raw: bytes, channels: int = CAPTURE_CHANNELS, channel: int = MIC_CHANNEL) -> bytes:
    """Drop every capture channel but the processed tap."""
    import numpy as np
    if not 0 <= channel < channels:
        raise ValueError(f'Channel {channel} is outside {channels} capture channels; pick another and retry')
    samples = np.frombuffer(raw, '<i2').reshape(-1, channels)
    return samples[:, channel].astype('<i2').tobytes()


class Pacer:
    """Writes 20 ms chunks on the Mac clock, so the played position stays known.

    The device holds at most its own buffer ahead of what the Mac has written, so the played
    position is what was written minus that buffer. Slowing, fading and cutting therefore land
    within one buffer plus one chunk.
    """

    def __init__(self, buffer_ms: int = BUFFER_MS, now=time.monotonic, sleep=time.sleep):
        self.buffer_samples = int(buffer_ms * RATE / 1000)
        self.now = now
        self.sleep = sleep
        self.written = 0
        self.started = None

    def reset(self):
        self.written = 0
        self.started = None

    def feed(self, process, samples) -> None:
        import numpy as np
        if self.started is None:
            self.started = self.now()
        payload = (np.clip(np.asarray(samples, dtype='float32'), -1, 1) * 32767).astype('<i2')
        # The sink is dmix and only takes two channels, so each mono sample goes to both.
        process.stdin.write(np.repeat(payload, 2).tobytes())
        self.written += len(payload)
        delay = (self.started + self.written / RATE) - self.now()
        if delay > 0:
            self.sleep(delay)

    def played_samples(self) -> int:
        return max(0, self.written - self.buffer_samples)

    def played_seconds(self) -> float:
        return self.played_samples() / RATE


def pacer(now=time.monotonic, sleep=time.sleep) -> Pacer:
    return Pacer(now=now, sleep=sleep)


@dataclass
class Session:
    host: str
    results: dict = field(default_factory=dict)
    lock: object = None


def run(host: str | None = None, command: str = '') -> subprocess.CompletedProcess:
    return subprocess.run(ssh_argv(command, host), capture_output=True, text=True)


def post(host: str | None = None, path: str = '/') -> str:
    """One POST to the robot daemon, answered by curl on the robot itself."""
    result = run(host, f"curl -sS -X POST {API_BASE}{path}")
    if result.returncode != 0:
        raise RuntimeError(f'POST {path} failed with code {result.returncode}: {result.stderr.strip()}; '
                           'check the robot daemon and retry')
    return result.stdout.strip()


class Lock:
    """Holds the kit lock on the robot for the whole session."""

    def __init__(self, process, path: str = LOCK_PATH):
        self.process = process
        self.path = path
        self.released = False

    def release(self) -> bool:
        try:
            if self.process.stdin is not None:
                self.process.stdin.close()
            self.process.wait(timeout=5)
        except Exception:  # noqa: BLE001 - a dead lock holder must never block restore
            pass
        try:
            if self.process.poll() is None:
                self.process.terminate()
        except Exception:  # noqa: BLE001 - same reason
            pass
        self.released = True
        return True


def hold_lock(host: str | None = None, path: str = LOCK_PATH) -> Lock:
    command = f"exec flock -w 30 {path} cat"
    process = subprocess.Popen(ssh_argv(command, host), stdout=subprocess.DEVNULL,
                               stderr=subprocess.PIPE, stdin=subprocess.PIPE)
    return Lock(process, path)


def setup(host: str | None = None) -> Session:
    """Stop the running app and kit, take the lock, then wake the robot."""
    session = Session(host or DEFAULT_HOST)
    session.results['app'] = post(session.host, '/api/apps/stop-current-app')
    stop = run(session.host, f"pkill -f '{AGENT_PYTHON}' || true")
    session.results['kit'] = stop.stdout.strip() or stop.stderr.strip()
    session.lock = hold_lock(session.host)
    session.results['motors'] = post(session.host, '/api/motors/set_mode/enabled')
    session.results['wake'] = post(session.host, '/api/move/play/wake_up')
    return session


def restore(session: Session | None = None, host: str | None = None) -> dict:
    """Sleep the robot, drop the lock and hand the kit back. Always safe to call twice."""
    target = session.host if session else (host or DEFAULT_HOST)
    result: dict = {}
    steps = [('sleep', '/api/move/play/goto_sleep'), ('disabled', '/api/motors/set_mode/disabled')]
    for name, path in steps:
        try:
            result[name] = post(target, path)
        except RuntimeError as exc:
            result[name] = str(exc)
    if session and session.lock is not None:
        result['released'] = session.lock.release()
        session.lock = None
    restart = run(target, 'cd ~/maipai-agent; nohup setsid bash run.sh > /tmp/maipai-agent-restart.log '
                          '2>&1 < /dev/null &')
    result['restart'] = restart.returncode
    return result


def close(capture, playback) -> None:
    for process in (capture, playback):
        for stream in (getattr(process, 'stdout', None), getattr(process, 'stdin', None)):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass