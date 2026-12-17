#!/bin/bash
# Intent: keep the robot's system journal across reboots, capped, so a power cut or a crash leaves logs to read (N07, CR-27).
# Usage: 30-journal.sh apply | undo | pre-deploy | post-deploy   (run by agent-deploy.sh)
# Pollen's image sets Storage=volatile; a later drop-in sets persistent with a 200 MB cap. undo removes the drop-in.
# Placement: Reachy-only body hook; interim until commons C3 (removal in slice 41). Upstream: none.
KIT="${KIT:-$HOME/maipai-agent}"
. "$(dirname "${BASH_SOURCE[0]}")/lib-root.sh"
DROPIN=/etc/systemd/journald.conf.d/zz-maipai.conf
case "${1:-}" in
  apply)
    sys journal apply >/dev/null || { echo "journal: could not apply the journal setting. Check the robot with: systemctl status systemd-journald" >&2; exit 1; }
    echo "journal: persistent, capped at 200 MB"
    ;;
  undo)
    sys journal undo
    echo "journal: back to Pollen's setting (volatile after the next reboot)"
    ;;
  pre-deploy|post-deploy) exit 0 ;;
  *) echo "usage: 30-journal.sh apply|undo|pre-deploy|post-deploy" >&2; exit 2 ;;
esac
