"""The handling watch reads the daemon's state stream, and falls back to slow requests when the stream is down."""
import json
import threading
import time

import pytest
import websockets

import handling_watch


@pytest.fixture
def resting_state():
    return {
        "motion": "resting",
        "posture": "upright",
        "motors_on": True,
        "head_pose": {"roll": 0.0, "pitch": 0.0, "yaw": 0.0},
        "imu": {"accelerometer": [0.0, 0.0, 9.81], "gyroscope": [0.0, 0.0, 0.0], "quaternion": [1, 0, 0, 0]},
    }


class StateServer:
    """A stand-in for the daemon's state stream: one frame every 50 ms to each client."""

    def __init__(self, state):
        from websockets.sync.server import serve
        self.state, self.frames = state, True
        self.server = serve(self._handler, "127.0.0.1", 0)
        self.url = f"ws://127.0.0.1:{self.server.socket.getsockname()[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def _handler(self, socket):
        try:
            while self.frames:
                socket.send(json.dumps(self.state))
                time.sleep(0.05)
        except websockets.ConnectionClosed:
            pass

    def close(self):
        if self.frames:
            self.frames = False
            self.server.shutdown()
            self.thread.join(timeout=2)


def start_watch(state, url):
    samples = []
    calls = []
    def get_json(path):
        calls.append(path)
        return {"control_mode": "enabled"} if "with_control_mode" in path else state
    logs = []
    actions = handling_watch.start(get_json, lambda *a, **k: None, lambda *a: None, logs.append,
                                   on_state=lambda now, value: samples.append(dict(value)), stream_url=url)
    return actions, samples, (calls, logs)


def test_stream_delivers_frames_and_reads_control_mode_occasionally(resting_state):
    server = StateServer(resting_state)
    try:
        _, samples, (calls, logs) = start_watch(resting_state, server.url)
        time.sleep(1.5)
        assert len(samples) >= 15
        assert len(calls) <= 4                    # only the control mode, once a second
        assert not any("stream closed" in line for line in logs)
        assert all("control_mode" in state for state in samples)
    finally:
        server.close()


def test_closed_stream_falls_back_to_slow_polling(resting_state):
    server = StateServer(resting_state)
    try:
        server.close()
        _, samples, (calls, logs) = start_watch(resting_state, server.url)
        time.sleep(1.5)
        assert 0 < len(samples) <= 9              # four requests a second, not twenty
        assert sum("stream closed" in line and "Reading by request" in line for line in logs) == 1
    finally:
        server.close()
