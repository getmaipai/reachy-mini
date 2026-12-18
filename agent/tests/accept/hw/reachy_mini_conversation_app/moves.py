import threading
import time


class MovementManager:
    """Plays queued moves one after another at 50 Hz by calling robot.set_target (which the library stand-in logs)."""

    def __init__(self, robot, hz=50.0):
        self.robot, self.period = robot, 1.0 / hz
        self.queue, self.current, self.started = [], None, 0.0
        self.lock = threading.Lock()
        self._stop = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def queue_move(self, move):
        with self.lock:
            self.queue.append(move)

    def clear_move_queue(self):
        with self.lock:
            self.queue.clear()
            self.current = None         # the head stays where the last tick left it

    def stop(self):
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
