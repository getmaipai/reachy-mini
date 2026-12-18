"""The daemon stand-in records every POST with its time and body, and the arecord stand-in plays the WAV named by ACCEPT_MIC_WAV in real time."""
import json
import os
import subprocess
import sys
import time
import urllib.request
import wave
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import fake_daemon  # noqa: E402


def test_the_daemon_records_posts_with_time_and_body():
    server, base = fake_daemon.start()
    try:
        before = time.time()
        request = urllib.request.Request(base + "/api/move/goto", data=json.dumps({"head_pose": {"yaw": 0.3}}).encode(), method="POST", headers={"Content-Type": "application/json"})
        urllib.request.urlopen(request, timeout=5).read()
        urllib.request.urlopen(urllib.request.Request(base + "/api/move/play/goto_sleep", method="POST"), timeout=5).read()
        rows = server.records
        assert [r["path"] for r in rows] == ["/api/move/goto", "/api/move/play/goto_sleep"]
        assert rows[0]["body"] == {"head_pose": {"yaw": 0.3}} and rows[1]["body"] is None
        assert before <= rows[0]["t"] <= rows[1]["t"]
        assert server.posted == ["/api/move/goto", "/api/move/play/goto_sleep"]      # the old list still works
    finally:
        server.shutdown()


def test_arecord_plays_the_wav_as_raw_stereo_at_real_time(tmp_path):
    wav = tmp_path / "mic.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes((b"\x10\x00" * 16000))           # one second, mono
    env = dict(os.environ, ACCEPT_MIC_WAV=str(wav))
    start = time.time()
    out = subprocess.run([str(HERE / "hw/bin/arecord"), "-q", "-D", "reachymini_audio_src", "-f", "S16_LE", "-r", "16000", "-c", "2", "-t", "raw"],
                         env=env, capture_output=True, timeout=20)
    took = time.time() - start
    assert len(out.stdout) == 16000 * 2 * 2             # one second of two-channel 16 bit samples
    assert 0.8 <= took <= 3.0                             # paced, not dumped at once
    assert out.stdout[:4] == b"\x10\x00\x10\x00"          # the mono sample is copied to both channels
