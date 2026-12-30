"""Shape each request the interim front sends to Local Mini's model so a 1.7B model keeps answering what was asked.

Intent: Pollen's app sends a 4.4k-token prompt (persona plus 21 tools) and the front adds every earlier turn. A small model that
has said the same answer twice says it again to anything casual ("Anything else?" gets "I'm doing well, thanks!" every time).
This proxy sits between the front and llama-server on loopback and fixes the request, never the reply:
  1. drops an earlier turn whose answer repeats a later one, so the model never sees its own loop;
  2. keeps only the last few turns (the front's own history stays intact);
  3. keeps the small tool set Local Mini can use (time, body moves, volume, sleep) and drops the cloud and camera tools;
  4. sets sampling the front leaves at llama-server defaults, and adds one short rule against repeating.
Usage: python3 mini_shape.py LISTEN_PORT UPSTREAM_URL      (stdlib only; the front's venv Python runs it)
Placement: robot-only interim next to the front; retired with it. Rollback: point the front at the model server again (serve.sh).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEEP_TURNS = 4  # last user turns kept (each with the answer that followed)
KEEP_TOOLS = frozenset({
    "dance", "stop_dance", "play_emotion", "stop_emotion", "move_head", "sweep_look", "head_tracking",
    "idle_do_nothing", "go_to_sleep", "volume_control", "get_time", "robot_status",
})
SAMPLING = {"temperature": 0.7, "top_p": 0.9, "top_k": 40, "repeat_penalty": 1.1, "presence_penalty": 0.3}
RULE = (
    "\n\n## LOCAL RULES (override anything above)\nReply to the user's newest message only, in one short sentence. "
    "Do not say \"quick system hiccup\". If the user says you already said something, reply: "
    "\"Sorry about that. What would you like to talk about?\""
)


def _text(message: dict) -> str:
    content = message.get("content")
    if isinstance(content, str):
        return content.strip()
    return json.dumps(content) if content else ""


def drop_repeats(history: list[dict]) -> list[dict]:
    """Remove an assistant answer that a later assistant answer repeats, with the user turn(s) just before it."""
    seen_later: set[str] = set()
    drop: set[int] = set()
    for i in range(len(history) - 1, -1, -1):
        m = history[i]
        if m.get("role") != "assistant" or m.get("tool_calls"):
            continue
        text = _text(m).lower()
        if not text:
            continue
        if text in seen_later:
            drop.add(i)
            j = i - 1
            while j >= 0 and history[j].get("role") == "user":
                drop.add(j)
                j -= 1
        seen_later.add(text)
    return [m for i, m in enumerate(history) if i not in drop]


def last_turns(history: list[dict], keep: int = KEEP_TURNS) -> list[dict]:
    """Cut at a user message so a tool call is never split from its result."""
    starts = [i for i, m in enumerate(history) if m.get("role") == "user"]
    if len(starts) <= keep:
        return history
    return history[starts[-keep]:]


def shape(body: dict) -> dict:
    """Return the request body as the model should see it. Bodies that are not objects, or have no messages, pass through."""
    if not isinstance(body, dict):
        return body
    messages = body.get("messages")
    if not isinstance(messages, list) or not messages:
        return body
    out = dict(body)
    head = [m for m in messages[:1] if m.get("role") == "system"]
    rest = messages[len(head):]
    rest = last_turns(drop_repeats(rest))
    if head and isinstance(head[0].get("content"), str) and RULE not in head[0]["content"]:
        head = [dict(head[0], content=head[0]["content"] + RULE)]
    out["messages"] = head + rest
    tools = body.get("tools")
    if isinstance(tools, list):
        kept = [t for t in tools if ((t.get("function") or t).get("name")) in KEEP_TOOLS]
        if kept:
            out["tools"] = kept
    for key, value in SAMPLING.items():
        out.setdefault(key, value)
    return out


def serve(port: int, upstream: str) -> None:
    log = os.environ.get("MINI_SHAPE_LOG")

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"  # close after each reply, so streamed bodies need no length

        def _forward(self, data: bytes | None) -> None:
            req = urllib.request.Request(upstream + self.path, data, {"Content-Type": "application/json"})
            try:
                resp = urllib.request.urlopen(req, timeout=120)
            except urllib.error.HTTPError as exc:
                resp = exc
            except OSError as exc:
                self.send_error(502, f"Local Mini's model server did not answer ({exc}). Restart it with serve.sh start.")
                return
            self.send_response(resp.status if hasattr(resp, "status") else resp.code)
            self.send_header("Content-Type", resp.headers.get("Content-Type", "application/json"))
            self.end_headers()
            while True:
                chunk = resp.read1(4096) if hasattr(resp, "read1") else resp.read(4096)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()

        def do_GET(self) -> None:
            self._forward(None)

        def do_POST(self) -> None:
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                shaped = json.dumps(shape(json.loads(raw))).encode()
            except ValueError:
                shaped = raw
            if log:
                with open(log, "a", encoding="utf-8") as fh:
                    fh.write(raw.decode("utf-8", "replace") + "\n")
            self._forward(shaped)

        def log_message(self, *args: object) -> None:
            return

    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python3 mini_shape.py LISTEN_PORT UPSTREAM_URL")
    serve(int(sys.argv[1]), sys.argv[2].rstrip("/"))
