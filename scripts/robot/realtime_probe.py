"""Ask the interim front (OpenAI Realtime subset) one recorded question and report what came back as JSON.

Usage: python realtime_probe.py [ws-url] [wav]   (default ws://127.0.0.1:8791/v1/realtime and agent/route-a/fixtures/hello-16k.wav)
Run it with the front's own Python (it has websockets): ~/.local/share/maipai-reachy-host/route-a/venv/bin/python.
Prints one JSON line: tools_sent, tools_echoed, reply_audio_chunks, reply_audio_bytes, events_missing, first_audio_s, transcript.
"""
import base64
import json
import os
import sys
import time
import wave

from websockets.sync.client import connect

HERE = os.path.dirname(os.path.abspath(__file__))
WANT_EVENTS = ("session.updated", "response.created", "response.done")
AUDIO_DELTAS = ("response.audio.delta", "response.output_audio.delta")
TOOL_COUNT = 17


def tools():
    return [
        {"type": "function", "name": "tool_%02d" % i, "description": "Probe tool %d." % i,
         "parameters": {"type": "object", "properties": {"x": {"type": "string"}}, "required": []}}
        for i in range(TOOL_COUNT)
    ]


def main(url, wav_path):
    with wave.open(wav_path, "rb") as w:
        rate, pcm = w.getframerate(), w.readframes(w.getnframes())
    seen, audio_bytes, chunks, first_audio, transcript, echoed = set(), 0, 0, None, "", 0
    with connect(url, open_timeout=10, max_size=None) as ws:
        ws.send(json.dumps({"type": "session.update", "session": {
            "type": "realtime", "instructions": "Answer in one short sentence.", "tools": tools()}}))
        step = rate * 2 // 10  # 100 ms per message
        silence = b"\x00" * (rate * 2 * 2)  # two seconds so the server's voice activity detector ends the turn
        started = time.monotonic()
        for i in range(0, len(pcm + silence), step):
            ws.send(json.dumps({"type": "input_audio_buffer.append", "audio": base64.b64encode((pcm + silence)[i:i + step]).decode()}))
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            try:
                event = json.loads(ws.recv(timeout=max(0.1, deadline - time.monotonic())))
            except TimeoutError:
                break
            kind = event.get("type", "")
            if os.environ.get("PROBE_DEBUG"): print(kind, json.dumps(event)[:300], file=sys.stderr)
            seen.add(kind)
            if kind == "session.updated":
                echoed = len((event.get("session") or {}).get("tools") or [])
            if kind in AUDIO_DELTAS:
                if first_audio is None:
                    first_audio = round(time.monotonic() - started, 2)
                chunks += 1
                audio_bytes += len(base64.b64decode(event.get("delta") or ""))
            if "transcript" in kind and event.get("delta"):
                transcript += event["delta"]
            if kind == "response.done":
                break
    print(json.dumps({"tools_sent": TOOL_COUNT, "tools_echoed": echoed, "reply_audio_chunks": chunks,
                      "reply_audio_bytes": audio_bytes, "events_missing": len([e for e in WANT_EVENTS if e not in seen]),
                      "first_audio_s": first_audio, "transcript": transcript.strip()[:120]}))
    return 0


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "ws://127.0.0.1:8791/v1/realtime"
    wav = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..", "..", "spark", "route-a", "fixtures", "hello-16k.wav")
    sys.exit(main(url, wav))
