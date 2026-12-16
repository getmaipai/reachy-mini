"""A stand-in for an owner's own AI stack: OpenAI-style chat, speech-to-text and text-to-speech on 127.0.0.1, with each part switchable."""

from __future__ import annotations

import io
import json
import threading
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPLY = "Hello from the test stack."
TRANSCRIPT = "what time is it"


def silent_wav(seconds: float = 0.2, rate: int = 22050) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate))
    return buf.getvalue()


class OwnStack:
    """Start with ``with OwnStack(stt=False) as s:`` then use ``s.url``. A switched-off part answers 404."""

    def __init__(self, *, chat=True, stt=True, tts=True, models=True, tools=True, vision=True) -> None:
        self.on = {"chat": chat, "stt": stt, "tts": tts, "models": models, "tools": tools, "vision": vision}
        self.requests: list[str] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, status, body: bytes, ctype="application/json"):
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                outer.requests.append("GET " + self.path)
                if self.path.endswith("/models") and outer.on["models"]:
                    self._send(200, json.dumps({"data": [{"id": "test"}]}).encode())
                else:
                    self._send(404, b"{}")

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n)
                outer.requests.append("POST " + self.path)
                if self.path.endswith("/chat/completions") and outer.on["chat"]:
                    body = json.loads(raw or b"{}")
                    msgs = body.get("messages", [])
                    has_image = any(isinstance(m.get("content"), list) and any(p.get("type") == "image_url" for p in m["content"]) for m in msgs)
                    if has_image and not outer.on["vision"]:
                        return self._send(400, b'{"error":"images not supported"}')
                    if body.get("tools") and outer.on["tools"]:
                        msg = {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "t", "arguments": "{}"}}]}
                        return self._send(200, json.dumps({"choices": [{"message": msg}]}).encode())
                    if body.get("stream"):
                        chunk = json.dumps({"choices": [{"delta": {"content": REPLY}}]})
                        data = f"data: {chunk}\n\ndata: [DONE]\n\n".encode()
                        return self._send(200, data, "text/event-stream")
                    return self._send(200, json.dumps({"choices": [{"message": {"role": "assistant", "content": REPLY}}]}).encode())
                if self.path.endswith("/audio/transcriptions") and outer.on["stt"]:
                    return self._send(200, json.dumps({"text": TRANSCRIPT}).encode())
                if self.path.endswith("/audio/speech") and outer.on["tts"]:
                    return self._send(200, silent_wav(), "audio/wav")
                self._send(404, b"{}")

        self._srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._srv.server_address[1]}"

    def __enter__(self):
        threading.Thread(target=self._srv.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self._srv.shutdown()
        self._srv.server_close()
