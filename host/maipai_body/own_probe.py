"""Not called yet; own mode, honest about the owner's stack: one small request per part says what it can do and what it lacks.

Meant for the Own setup page's Test button and the status. Never raises: a part that errors counts as lacking.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass

import requests

_CHAT = "/v1/chat/completions"
_TINY_PNG = base64.b64encode(
    bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c63f8cfc0f01f0005000201a7c3d3250000000049454e44ae426082")
).decode()
_SAYS = {
    "speech to text": "the robot cannot hear you through it",
    "text to speech": "the robot cannot speak through it",
    "tool calls": "the robot will not set timers or run actions by voice",
    "picture input": "the robot will not describe what its camera sees",
}


@dataclass(frozen=True)
class OwnReport:
    url: str
    reachable: bool
    stt: bool
    tts: bool
    tools: bool
    vision: bool

    @property
    def lacks(self) -> tuple[str, ...]:
        if not self.reachable:
            return ()
        pairs = (("speech to text", self.stt), ("text to speech", self.tts), ("tool calls", self.tools), ("picture input", self.vision))
        return tuple(name for name, ok in pairs if not ok)

    def say(self) -> str:
        if not self.reachable:
            return f"I could not reach your model at {self.url}. Check the address and that the server is running."
        if not self.lacks:
            return "Your stack works for talking, hearing, tools and pictures."
        why = "; ".join(f"{name}: {_SAYS[name]}" for name in self.lacks)
        return f"Your stack works for talking. It lacks: {', '.join(self.lacks)}. That means {why}."


def _join(base: str, path: str) -> str:
    base = base.rstrip("/")
    if base.endswith(path):
        return base
    if base.endswith("/v1") and path.startswith("/v1/"):
        return base + path[3:]
    return base + path


def probe(llm_url: str, model: str, stt_url: str = "", tts_url: str = "", *, session: requests.Session | None = None, timeout: float = 5.0) -> OwnReport:
    s = session or requests.Session()

    def post(url, **kw) -> bool:
        try:
            return s.post(url, timeout=timeout, **kw).ok
        except Exception:
            return False

    def chat(extra: dict) -> bool:
        return post(_join(llm_url, _CHAT), json={"model": model, "max_tokens": 16, "stream": False, **extra})

    try:
        reachable = bool(s.get(_join(llm_url, "/v1/models"), timeout=timeout).ok) or chat({"messages": [{"role": "user", "content": "Say ok."}]})
    except Exception:
        reachable = chat({"messages": [{"role": "user", "content": "Say ok."}]})
    if not reachable:
        return OwnReport(llm_url, False, False, False, False, False)
    tool = {"type": "function", "function": {"name": "ping", "description": "Reply to a ping.", "parameters": {"type": "object", "properties": {}}}}
    image = [{"type": "text", "text": "What is this?"}, {"type": "image_url", "image_url": {"url": "data:image/png;base64," + _TINY_PNG}}]
    wav = _silent_wav()
    return OwnReport(
        url=llm_url,
        reachable=True,
        stt=bool(stt_url) and post(_join(stt_url, "/v1/audio/transcriptions"), files={"file": ("probe.wav", wav, "audio/wav")}, data={"model": model}),
        tts=bool(tts_url) and post(_join(tts_url, "/v1/audio/speech"), json={"model": model, "input": "ok", "response_format": "wav"}),
        tools=_has_tool_call(s, _join(llm_url, _CHAT), model, tool, timeout),
        vision=chat({"messages": [{"role": "user", "content": image}]}),
    )


def _has_tool_call(session, url, model, tool, timeout) -> bool:
    try:
        r = session.post(
            url,
            json={"model": model, "max_tokens": 32, "stream": False, "tools": [tool], "tool_choice": "required",
                  "messages": [{"role": "user", "content": "Call the ping tool."}]},
            timeout=timeout,
        )
        return bool(r.ok and r.json()["choices"][0]["message"].get("tool_calls"))
    except Exception:
        return False


def _silent_wav() -> bytes:
    import io
    import wave

    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * 1600)
    return buf.getvalue()
