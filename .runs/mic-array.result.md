Test: `host/.venv/bin/python -m pytest -q agent/tests/test_mic_array.py` PASS (7 tests)
Test: `host/.venv/bin/python -m py_compile agent/mic_array.py agent/measure_mic_array.py` PASS
Test: `bash scripts/verify.sh host` FAIL at check; `../.github` standards checkout missing or older than std-v0.4.3
Test: `bash scripts/check.sh` FAIL for the same missing standards checkout
First test run: FAIL before `mic_array.py` existed (ModuleNotFoundError), as required
Files: `agent/mic_array.py`, `agent/measure_mic_array.py`, `agent/tests/test_mic_array.py`
Files: `docs/dev/agent/design-lessons.md`, generated `docs/design/index/docs.md`
Seam reports daemon beam measurements and raw levels for assumed channels 2 to 5.
Measurement command is read-only and does not change chip parameters.
Open: raw channel mapping needs the planned tap test; no robot measurement or deployment was done.
Open: live daemon behavior and six-channel capture were not tested on a robot.
