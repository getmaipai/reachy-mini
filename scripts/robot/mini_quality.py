"""Talk to the interim front like the robot does, silently, and score whether Local Mini answers what was asked.

Usage: python mini_quality.py [ws-url]   (default ws://127.0.0.1:8791/v1/realtime; run with the front's own Python, it has websockets)
Each prompt is spoken with the Mac's `say`, streamed at real-time pace with silence in between (like the robot's microphone), and the
reply audio is discarded. The conversation starts with three earlier turns that all got the same answer, the state that used to
lock the model. Prints one JSON line: replies, distinct_relevant, first_audio_p95_s, fails. Exit 0 when 12 of 12 pass.
"""
import base64
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import wave

from websockets.sync.client import connect

LOOP = "I'm doing well, thanks! How about you?"
SEED = [("How are you?", LOOP), ("How about you?", LOOP), ("I'm okay.", LOOP)]
# (prompt, regex the reply must match; None means: any reply that is not a repeat of the loop answer)
PROMPTS = [
    ("What is the capital of France?", r"paris"),
    ("Tell me a joke about cats.", r"cat|purr|meow|kitten|whisker|feline"),
    ("What is two plus three?", r"\b5\b|five"),
    ("Anything else?", None),
    ("Name a color of the rainbow.", r"red|orange|yellow|green|blue|indigo|violet|purple"),
    ("Can you spell the word banana?", r"b-?\s?a-?\s?n-?\s?a-?\s?n-?\s?a"),
    ("What is the biggest planet in the solar system?", r"jupiter"),
    ("You sound a little funny.", None),
    ("Say goodbye to me.", r"bye|farewell|see you|take care"),
    ("What do you like to do for fun?", None),
    ("What color is the sky on a clear day?", r"blue"),
    ("You already said that.", None),
]
FRAME = 3200  # 100 ms of 16 kHz 16-bit mono
GAP_S = float(os.environ.get("MINI_QUALITY_GAP", "2.5"))


def speech(text):
    folder = tempfile.mkdtemp()
    subprocess.run(["say", "-o", folder + "/a.wav", "--data-format=LEI16@16000", text], check=True)
    with wave.open(folder + "/a.wav", "rb") as w:
        return w.readframes(w.getnframes())


def words(text):
    return set(re.findall(r"[a-z']{4,}", text.lower())) - {"what", "that", "this", "your", "have", "with", "about", "tell", "name"}


def judge(prompt, want, reply, previous):
    """Return '' when the reply is distinct and relevant, else the reason it failed."""
    low = reply.lower()
    if not reply.strip():
        return "empty"
    if previous is not None and low.strip() == previous.lower().strip():
        return "same_as_previous"
    if low.strip() == LOOP.lower():
        return "loop_answer"
    if want is not None and not re.search(want, low):
        return "not_relevant"
    if want is None and not (words(prompt) & words(reply)) and len(reply.split()) < 3:
        return "too_short"
    return ""


def run(url):
    frames, stop = queue.Queue(), threading.Event()
    results = []
    with connect(url, open_timeout=10, max_size=None) as ws:
        ws.send(json.dumps({"type": "session.update", "session": {
            "type": "realtime", "instructions": "You are Reachy Mini: a friendly, compact robot. Respond in 1-2 sentences.",
            "audio": {"input": {"transcription": {"model": "gpt-4o-transcribe", "language": "en"},
                                "turn_detection": {"type": "server_vad", "interrupt_response": True}}}}}))
        for user, assistant in SEED:
            ws.send(json.dumps({"type": "conversation.item.create", "item": {
                "type": "message", "role": "user", "content": [{"type": "input_text", "text": user}]}}))
            ws.send(json.dumps({"type": "conversation.item.create", "item": {
                "type": "message", "role": "assistant", "content": [{"type": "output_text", "text": assistant}]}}))

        def mic():
            due = time.monotonic()
            while not stop.is_set():
                try:
                    chunk = frames.get_nowait()
                except queue.Empty:
                    chunk = b"\x00" * FRAME
                try:
                    ws.send(json.dumps({"type": "input_audio_buffer.append", "audio": base64.b64encode(chunk).decode()}))
                except Exception:
                    return
                due += 0.1
                time.sleep(max(0.0, due - time.monotonic()))

        threading.Thread(target=mic, daemon=True).start()
        previous = LOOP
        for prompt, want in PROMPTS:
            pcm = speech(prompt)
            for i in range(0, len(pcm), FRAME):
                frames.put(pcm[i:i + FRAME].ljust(FRAME, b"\x00"))
            spoken_at = time.monotonic() + len(pcm) / 32000
            text, first, done = "", None, False
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                try:
                    event = json.loads(ws.recv(timeout=0.5))
                except TimeoutError:
                    if done:
                        break
                    continue
                kind = event.get("type", "")
                if kind.endswith("audio.delta") and first is None:
                    first = round(time.monotonic() - spoken_at, 2)
                if kind.endswith("transcript.delta") or kind.endswith("text.delta"):
                    text += event.get("delta", "")
                if kind == "response.done":
                    done = True
                    deadline = min(deadline, time.monotonic() + GAP_S)
            reply = text.strip()
            results.append({"prompt": prompt, "reply": reply, "first_audio_s": first, "fail": judge(prompt, want, reply, previous)})
            previous = reply
        stop.set()
    return results


def summarize(results):
    ok = [r for r in results if not r["fail"]]
    firsts = sorted(r["first_audio_s"] for r in results if r["first_audio_s"] is not None)
    p95 = firsts[min(len(firsts) - 1, int(len(firsts) * 0.95))] if firsts else None
    return {"replies": len(results), "distinct_relevant": len(ok), "first_audio_p95_s": p95,
            "fails": [(r["prompt"][:30], r["fail"], r["reply"][:50]) for r in results if r["fail"]]}


if __name__ == "__main__":
    summary = summarize(run(sys.argv[1] if len(sys.argv) > 1 else "ws://127.0.0.1:8791/v1/realtime"))
    print(json.dumps(summary))
    sys.exit(0 if summary["distinct_relevant"] == len(PROMPTS) else 1)
