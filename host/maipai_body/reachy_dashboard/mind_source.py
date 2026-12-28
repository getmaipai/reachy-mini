"""Duck typed bridge from the dashboard mind view to the MaiPai Agent tap."""
from __future__ import annotations

import base64
import json
import subprocess
import threading

from maipai_body.reachy_dashboard.robot_agent import _ssh_argv, _resolve_key


class MindSource:
    def __init__(self, server):
        kit = server.extras.get("robot_agent")
        self.host = getattr(kit, "host", "reachy-mini.local")
        self.key = _resolve_key(getattr(kit, "key", None))
        self.publish = None
        self.frame = None
        self.process = None
        self.thread = None
        self.stop_event = threading.Event()
        self.error = None

    def start(self, publish, frame):
        self.publish, self.frame = publish, frame
        self.stop_event.clear()
        if self.thread and self.thread.is_alive():
            return
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        delay = 1
        while not self.stop_event.is_set():
            command = "~/maipai-agent/.venv/bin/python -m maipai_bot_host.mind_stream"
            argv = self._runner_argv(command)
            try:
                # The robot side stops at end of input, so the pipe stays open until the viewer leaves.
                self.process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                delay = 1
                for line in self.process.stdout:
                    if self.stop_event.is_set(): break
                    try:
                        item = json.loads(line)
                        if "frame" in item: self.frame(base64.b64decode(item["frame"]))
                        else: self.publish(item)
                    except Exception:
                        continue
                code = self.process.wait(timeout=1)
                self.error = f"mind stream exited with status {code}"
            except Exception as exc:
                self.error = f"mind stream connection failed: {type(exc).__name__}; check SSH access and the MaiPai Agent install."
            finally:
                if self.process and self.process.poll() is None:
                    self.process.kill()
                self.process = None
            if not self.stop_event.wait(delay): delay = min(delay * 2, 30)

    def _runner_argv(self, command):
        return _ssh_argv(self.host, self.key, command)

    def stop(self):
        self.stop_event.set()
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=1)
            except Exception:
                self.process.kill()
        if self.thread: self.thread.join(timeout=2)

    def senses(self):
        unavailable = "Home keeps these private; its rules do not let a page show them."
        result = ([{"id": x, "label": label, "available": True, "why": ""} for x, label in (
            ("camera", "Camera"), ("hearing", "Hearing and sound direction"), ("handling", "Touch and tilt"),
            ("power", "Power and health"), ("motion", "Motion and aim"), ("decisions", "Decisions"))] +
            [{"id": "words", "label": "Words heard and said", "available": True, "why": ""},
             {"id": "identities", "label": "Names, objects and rooms", "available": True,
              "why": "Names, objects and rooms appear when Home looks. Home must send them."},
             {"id": "home", "label": "Why Home answered or not", "available": False, "why": unavailable}] +
            [{"id": x, "label": label, "available": False, "why": "No brain on this bot reports it yet."} for x, label in (("recall", "Recall"), ("reasoning", "Reasoning"))])
        if self.error:
            result.append({"id": "link", "label": "Robot link", "available": False, "why": self.error})
        return result


def mind_source(server):
    return MindSource(server)
