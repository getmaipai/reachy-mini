# Reachy Mini fixtures

Recorded 2026-12-10 from the robot itself (Reachy Mini Wireless, `reachy-mini-daemon` version `1.16.0`), over SSH
with `curl localhost:8000/...`, formatted with sorted keys. Network address and hardware id are removed.

- `openapi.json`: the daemon's OpenAPI schema (106 paths). sha256: see `shasum -a 256`; re-record to refresh.
- `daemon_status.json`: one `/api/daemon/status` response.
- `state_frames.jsonl`: real state-feed samples from `/api/state/ws/full`, recorded 2026-09-27 against
  version `1.11.0` in simulation (`scripts/record_fixtures.py`). Not yet re-recorded; the state shape is checked
  against 1.16.0 by `host/tests/test_openapi_paths.py`.

Never hand-edited. Re-record against a running daemon to refresh.
