import threading
import time


class MovementManager:
    """Plays queued moves one after another at 50 Hz by calling robot.set_target (which the library stand-in logs)."""

    def __init__(self, robot=None, hz=50.0, current_robot=None):
        self.robot, self.period = (robot or current_robot), 1.0 / hz
        self.queue, self.current, self.started = [], None, 0.0
        self.lock = threading.Lock()
        self._stop = threading.Event()
        if robot is not None:
            self.start()

    def set_speaking(self, on):
        self.speaking = bool(on)         # the real manager wobbles the antennas while she speaks; the stand-in only remembers

    def set_listening(self, on):
        self.listening = bool(on)

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def queue_move(self, move):
        self._log_queued(move)
        with self.lock:
            self.queue.append(move)

    def _log_queued(self, move):
        """One line per queued move to ACCEPT_QUEUE_LOG: whether it was asked through the head owner (head_control.inside_owner())."""
        import json
        import os
        path = os.environ.get("ACCEPT_QUEUE_LOG")
        if not path:
            return
        try:
            import head_control
            owned = head_control.inside_owner()
        except Exception:
            owned = None
        holds = move.duration == float("inf")
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "kind": "hold" if holds else "move", "owned": owned,
                                "thread": threading.current_thread().name}) + "\n")

    def clear_move_queue(self):
        with self.lock:
            self.queue.clear()
            self.current = None         # the head stays where the last tick left it

    def stop(self, reset_to_neutral=True):
        self._stop.set()

    def _run(self):
        while not self._stop.is_set():
            with self.lock:
                now = time.monotonic()
                if self.current is None and self.queue:
                    self.current, self.started = self.queue.pop(0), now
                elif self.current is not None and self.queue and now - self.started >= self.current.duration:
                    self.current, self.started = self.queue.pop(0), now
                move, t = self.current, now - self.started
            if move is not None:
                try:
                    head, antennas, body = move.evaluate(t)
                    self.robot.set_target(head=head, antennas=antennas, body_yaw=body)
                except Exception as exc:
                    import sys
                    print(f'stand-in manager: {type(move).__name__} {exc!r}', file=sys.stderr)
            time.sleep(self.period)
