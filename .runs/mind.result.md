Mind tap hooks: completed
State keys: mode and body_activity retain last changed value/time while unwatched.
Watch start: cached states replay once with original change timestamps.
Repeat handling: unchanged state emits no repeat; covered by tests.
Tick: camera feed loop calls mind_tap.tick().
Agent service: wake reason/bearing, awake idle, soft wake drop, ignored sound, sleeping mode.
Home body: skipped moves, search/wake scan, face follow/lock-on, recenter/idle, find requests.
Home client: speaking start/finish duration, head refusal via body, self voice first-on.
Power and health: sense events on change and at most every 5 seconds from report frames.
Tests: mind_tap 8 passed; full agent suite collection blocked by missing maipai_bot_host.aim (45 errors).
