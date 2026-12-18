# Hardware stand-ins for the acceptance tests

The acceptance tests (PERCEPT-G01 to G11) start `agent/agent_service.py` as a real subprocess. It needs three things a laptop does not have, so these small stand-ins sit first on `PYTHONPATH` and `PATH`:

- `reachy_eyes.py`: the LED board library. It answers the status check and drops every write.
- `bin/journalctl`: the robot journal, with no lines.
- The daemon: start `tests/fake_daemon.py` and set `AGENT_API` to its address. Modules that still hard-code `127.0.0.1:8000` (`home_body.py`, `home_survey.py`, `home_client.py`) need the same variable before a test can watch their moves.

With these the agent boots and stays up (checked 2026-12-17: no crash in 15 s). What is still missing for G01 to G04: a daemon that records poses, a WAV microphone input, a video input for the camera, and the head owner token on every move.
