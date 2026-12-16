---
title: "Dashboard feed stall: a reader slower than the 10 Hz feed loses it"
type: reference
audience: developer
---
# Dashboard feed stall

The dashboard shows "body lost" when its pump reads the 10 Hz feed slower than the daemon sends it: the keepalive pong queues behind unread frames. The drain fix (704f9b24) cures it, but the deployed release never contained it: `uv sync` reused a stale cached wheel. `host-deploy.sh` must force a rebuild and check the installed code.

Measured 2026-12-11 (UTC) on the robot and this Mac, read-only. Addresses are replaced with `192.0.2.x`.

## Cause

The pump (`maipai_bot_host/dashboard/telemetry.py` `_run`) reads one frame from `client.state_feed(10)`, calls `read_presence`, then waits a full period (0.1 s) before the next frame. Anything it does adds to that 0.1 s, so it always reads below 10 Hz.

1. Round 1: `get_face_target` called `get_tracked_face(wait=True)`. The SDK's `get_status` clears `status_received` after each read, so every call waited for the daemon's next 1 Hz status. The pump ran at 1 frame per second. Fixed in a93b58f8 (wait only for the first status).
2. Round 2, still open after a93b58f8: `read_presence` also calls `ReachyMiniClient.read`, a REST `GET /api/state/imu` with a new TCP connection each time, about 60 ms. Pump loop: 0.1 s wait plus 0.06 s, so 6 frames per second against 10.
3. In both rounds the rest is the same. The `websockets` 15.0.1 sync client stops reading the socket when more than 16 frames are queued (`max_queue=16`, `sync/messages.py` `maybe_pause`). The daemon's pong sits behind unread frames, the 20 s ping times out, and the client closes with 1011. The pump drains what was queued, then `recv()` raises `ConnectionClosedError` and `_mark_lost` latches `connected=False` for good.

The daemon side, the firewall and the Wi-Fi link are not involved (see "Ruled out").

## Proof

Round 1, the dashboard before a93b58f8:

| Time (UTC) | Source | Line |
|---|---|---|
| 03:42:08 to 03:43:38 | `/api/state` | `seq=10` at t+10 s, `seq=61` at t+60 s, `seq=101` at t+100 s: 1 frame per second |
| 03:42:48 | `dashboard.log` | `keepalive ping failed` ... `sent 1011 (internal error) keepalive ping timeout` |
| 03:44:19 onward | `/api/state` | `connected=False seq=142`, unchanged |

Round 1, two plain clients, no dashboard: a client reading 1 frame per 1.1 s failed with 1011 at t+168 s (frame 140 carried a daemon `timestamp` 2 minutes old); a client reading every frame ran 170 s clean. The face-status read timed 0.982 to 1.001 s per call.

Round 2, the real `TelemetryPump` and `ReachyMiniClient` from the deployed a93b58f8 release, with timing wrappers in a scratch copy and no dashboard server (so no HTTP polling or GIL load):

| Time (UTC) | Line |
|---|---|
| 03:58:54 | `connected=True seq=55 rate=6.2/s queued=22` `read: mean=55ms` `get_face_target: mean=0ms` `get_doa: mean=0ms` `feed_next: mean=0ms` |
| 03:59:44 | `connected=True seq=354 rate=6.0/s queued=194` |
| 04:00:09 to 04:00:14 | `keepalive ping failed` ... `sent 1011 (internal error) keepalive ping timeout` |
| 04:00:19 onward | `connected=False seq=549`, unchanged (the coordinator's proof froze at 552) |

Round 2 with the fix below patched into the same scratch harness, 150 s:

| Time (UTC) | Line |
|---|---|
| 04:02:29 | `dropped=272 connected=True seq=410 rate=6.0/s queued=0` |
| 04:03:44 | `dropped=549 connected=True seq=867 rate=6.0/s queued=0` |

No `keepalive` line and no `connected=False` in the whole run.

## Fix

**This repo, `host/maipai_body/bodies/reachy_mini/client.py`, `ReachyMiniStateFeed.__next__`.** After the blocking `recv()`, take every frame already queued and keep the last. The socket is then read at the daemon's pace whatever the reader does. Frames are stamped on receipt, so teach mode (`moves/teach.py`) gets the newest frame when it falls behind, never a stale one.

```python
        try:
            message = self._ws.recv()
            while True:  # keep only the newest frame; see dashboard-feed-stall.md
                try:
                    message = self._ws.recv(timeout=0)
                except TimeoutError:
                    break
        except Exception as error:  # websockets' own ConnectionClosed and friends
            self._client._mark_lost(error)
```

Failing-first test, `host/tests/test_state_feed_drain.py`:

```python
def test_state_feed_returns_the_newest_frame_and_leaves_nothing_queued(monkeypatch):
    from maipai_body.bodies.reachy_mini import client as mod
    state = lambda yaw: json.dumps({"head_pose": None, "antennas_position": None, "body_yaw": yaw, "doa": None})
    class QueuedWs:
        messages = [state(y) for y in (0.1, 0.2, 0.3, 0.4)]
        def recv(self, timeout=None):
            if not self.messages:
                raise TimeoutError
            return self.messages.pop(0)
        def close(self): pass
    ws = QueuedWs()
    monkeypatch.setattr(mod, "ws_connect", lambda url, open_timeout: ws)
    sdk = types.SimpleNamespace(client=types.SimpleNamespace(host="192.0.2.1", port=8000))
    def lost(error): raise AssertionError(error)
    body = types.SimpleNamespace(_reachy=sdk, _require_connected=lambda: None, _mark_lost=lost)
    frame = next(mod.ReachyMiniStateFeed(body))
    assert frame.body_yaw == 0.4 and ws.messages == []  # today: 0.1, three frames left queued
```

Keep a93b58f8: without it the pump still runs at 1 Hz and the page lags by up to 1 s.

## Round 3: the deployed release had old code

The 704f9b24 proof froze at `seq` 373 after about 65 s at 5.6 frames per second, the round 2 behavior. The release never held the drain fix:

| Check | Result |
|---|---|
| `releases/a93b58f8` `client.py` | `drain=0 md5=f897e684...` mtime 22:53:53 local |
| `releases/704f9b24` `client.py` | `drain=0 md5=f897e684...` mtime 22:53:53 local: byte-identical to a93b58f8 |
| repo `client.py` at 704f9b24 | `md5=54804c3a...`, has `recv(timeout=0)` |
| `diff -rq host/maipai_body <release>/maipai_body` | `client.py ... differ` (the only code difference) |
| scratch venv, the exact deploy command `uv sync --frozen --no-dev --extra reachy --no-editable` | `drain=0 md5=f897e684...`: stale |
| same plus `--reinstall-package maipai-reachy-mini` | `drain=1 md5=54804c3a...`: current |

Cause: uv caches the wheel it builds from a local project and rebuilds only when `pyproject.toml` (or `setup.py`, `setup.cfg`) changes, unless `tool.uv.cache-keys` says otherwise. The package version stayed 0.2.105, so every deploy since a93b58f8 installs that wheel. Any Python-only change deploys as old code. The 65 s against 95 s difference is run-to-run timing of the keepalive ping, not a new cause.

Proof that the drain fix works in the real dashboard: the same command as `dashboard-run.sh start` (`caffeinate -i python -m maipai_body.reachy_dashboard --daemon-host reachy-mini.local`), run from the rebuilt scratch venv on port 8651 and polled every 5 s:

| Time (UTC) | `/api/state` |
|---|---|
| 04:12:34 | `connected: true, seq: 32` (t+5 s) |
| 04:13:49 | `connected: true, seq: 489` (t+80 s) |
| 04:14:50 | `connected: true, seq: 856` (t+141 s) |
| 04:15:20 | `connected: true, seq: 1040` (t+171 s); `keepalive` lines in its log: 0 |

### Deploy fix (this repo, `scripts/host-deploy.sh`)

1. Add `--reinstall-package maipai-reachy-mini` to the `uv sync` line.
2. After the build, refuse a stale release:

```bash
SP=$(echo "$REL"/venv/lib/python3.*/site-packages)
diff -rq --exclude=__pycache__ --exclude=_spec --exclude=robot.example.toml host/maipai_body "$SP/maipai_body" >/dev/null \
  || { echo "host-deploy: the release holds different code from host/ (stale build cache). Deleted it; run host-deploy again."; rm -rf "${REL:?}"; exit 1; }
```

Failing-first test in `host/tests/test_host_deploy.py`: set `HOST_DEPLOY_BUILD` to a build that copies `host/maipai_body` into `$RELEASE_DIR/venv/lib/python3.13/site-packages/` and then appends a line to its `bodies/reachy_mini/client.py`. Assert the deploy exits 1, prints `stale build cache` and leaves no release folder. Today it prints `host-deploy: ok`.

Also: `dashboard-run.sh stop` leaves the Python process running, because the PID file holds `caffeinate` and `pkill -f` missed. A restart can leave the old process alive. Stop by `pgrep -f "python -m maipai_body.reachy_dashboard"` and confirm it is gone.

## Commons proposal (recommended, not required)

The fix above ends the stall on its own. `bot-host` `maipai_bot_host/dashboard/telemetry.py` `_run` still adds its work to every period. Pace by deadline so a slow presence read does not lower the frame rate on any bot:

```python
-                    for frame in feed:
+                    next_tick = time.monotonic()
+                    for frame in feed:
                         ...
-                        if self._stop.wait(period):
+                        next_tick += period
+                        if self._stop.wait(max(0.0, next_tick - time.monotonic())):
                             return
```

Test: a fake client whose feed yields at once and whose presence read sleeps 60 ms, `hz=10`; after 2 s, `snapshot()["seq"]` is at least 18 (today about 12). Also add one line to the `state_feed` docstring in `hal/seam.py`: a live feed yields the newest frame and never queues.

## Ruled out

| Candidate | Evidence |
|---|---|
| nftables `maipai_input` | Policy `accept`, `ct state established,related accept`; drop counter `packets 0 bytes 0` before and after |
| Port 8443 or UDP media | Not used: only `/ws/sdk` and `/api/state/ws/full` on TCP 8000 in the daemon journal |
| Link watchdog | `link gateway=192.0.2.1:ok brain=n/a` every 30 s; no `nmcli` action |
| Wi-Fi link or power save | A client reading every frame ran 170 s clean on the same link |
| Mac sleep, GIL load from page polling | Both rounds failed the same way with no dashboard server running |
| Other blocking SDK calls | Round 2 timings: `get_face_target`, `get_doa` and `feed_next` all 0 ms mean; only `read` (IMU REST) costs time |
| Larger frames than expected | `feed_next` (receive plus parse) is 0 ms; the queue grows by count, not size |
| Daemon session limits | `ws_full_state` has no idle timeout; no error in the daemon journal; no socket left behind |

## Side findings

- `iw dev wlan0 get power_save` reports `on` although `zz-maipai-wifi-powersave.conf` sets `wifi.powersave = 2`. It applies on the next Wi-Fi reconnect. Not the cause.
- Dashboard start posts `/api/media/release` and `/api/audio/config/apply` (`AudioConfigurator.on_connect` in `ReachyMiniClient.__init__`). A display-only page writes audio settings.
