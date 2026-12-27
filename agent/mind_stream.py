"""Stream the opt-in mind tap to stdout until the SSH pipe closes."""
import base64
import json
import os
import sys
import time
import select

ROOT = os.environ.get("MAIPAI_MIND_DIR", "/dev/shm/maipai-mind")


def main():
    watch = os.path.join(ROOT, "watch")
    events = os.path.join(ROOT, "events.jsonl")
    frame = os.path.join(ROOT, "frame.jpg")
    offset = None
    stamp = None
    try:
        while True:
            os.makedirs(ROOT, mode=0o700, exist_ok=True)
            os.chmod(ROOT, 0o700)
            if not hasattr(main, "_touch") or time.monotonic() - main._touch >= 2:
                with open(watch, "a"):
                    os.utime(watch, None)
                os.chmod(watch, 0o600)
                main._touch = time.monotonic()
            try:
                size = os.path.getsize(events)
                if offset is None or size < offset:
                    offset = size if offset is None else 0
                with open(events, "r") as source:
                    source.seek(offset)
                    for line in source:
                        sys.stdout.write(line)
                        sys.stdout.flush()
                    offset = source.tell()
            except OSError:
                pass
            try:
                info = os.stat(frame)
                current = (info.st_mtime_ns, info.st_size)
                if current != stamp:
                    with open(frame, "rb") as source:
                        payload = base64.b64encode(source.read()).decode("ascii")
                    print(json.dumps({"frame": payload}), flush=True)
                    stamp = current
            except OSError:
                pass
            try:
                ready, _, _ = select.select([sys.stdin], [], [], 0.2)
                if ready and not sys.stdin.readline(): return
            except (OSError, ValueError, AttributeError):
                return

    except (BrokenPipeError, OSError, KeyboardInterrupt):
        return


if __name__ == "__main__":
    main()
