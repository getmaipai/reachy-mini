#!/bin/bash
# Start the kit service on the robot. cron calls this at boot and every
# 5 minutes; the lock makes sure only one copy runs. It waits a while for the lock, so a
# restart right after a stop does not give up while the old copy is still closing.
KIT="$HOME/maipai-kit"
cd "$KIT" || exit 1
# Keep the kit's logs small: past 5 MB the last 1 MB is kept in <name>.1 and the log is emptied in place (the files stay open in append mode, so writers carry on).
for f in kit.log wake.log; do
  [ -f "$KIT/$f" ] && [ "$(stat -c %s "$KIT/$f" 2>/dev/null || echo 0)" -gt 5242880 ] && { tail -c 1048576 "$KIT/$f" > "$KIT/$f.1"; : > "$KIT/$f"; }
done
set -a
[ -f "$KIT/kit.env" ] && . "$KIT/kit.env"
set +a
# The motion governor goes in first: a daemon update removes it, and the kit moves nothing without it.
bash "$KIT/governor.sh" apply >> "$KIT/kit.log" 2>&1 || true
exec flock -w 30 /tmp/maipai-kit.lock "$KIT/.venv/bin/python" "$KIT/kit_service.py" >> "$KIT/kit.log" 2>&1
