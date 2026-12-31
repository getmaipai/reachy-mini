#!/bin/bash
# Start the kit service on the robot. cron calls this at boot and every
# 5 minutes; the lock makes sure only one copy runs. It waits a while for the lock, so a
# restart right after a stop does not give up while the old copy is still closing.
KIT="$HOME/maipai-agent"
cd "$KIT" || exit 1
# Keep the kit's logs small: past 5 MB the last 1 MB is kept in <name>.1 and the log is emptied in place (the files stay open in append mode, so writers carry on). The copy is synced first: a power cut in between must not lose both.
for f in agent.log wake.log; do
  [ -f "$KIT/$f" ] && [ "$(stat -c %s "$KIT/$f" 2>/dev/null || echo 0)" -gt 5242880 ] && { tail -c 1048576 "$KIT/$f" > "$KIT/$f.1" && sync "$KIT/$f.1" && : > "$KIT/$f"; }
done
# onnxruntime phones home to Microsoft unless told not to; every process the kit starts inherits this (the modules also set it themselves).
export ORT_DISABLE_TELEMETRY=1
set -a
[ -f "$KIT/agent.env" ] && . "$KIT/agent.env"
set +a
# The motion governor goes in first: a daemon update removes it, and the kit moves nothing without it.
bash "$KIT/governor.sh" apply >> "$KIT/agent.log" 2>&1 || true
# hang-guard.py ends a service that stops responding or passes its memory cap; the job above (every 5 minutes) starts it again.
exec flock -w 30 /tmp/maipai-agent.lock "$KIT/.venv/bin/python" "$KIT/system/hang-guard.py" "$KIT/agent_service.py" >> "$KIT/agent.log" 2>&1
