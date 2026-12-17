#!/bin/bash
# Intent: stop the pollen user's own PipeWire and WirePlumber, which reset the speaker volume when an SSH login starts them (AU13).
# Usage: 15-user-audio-off.sh apply | undo | pre-deploy | post-deploy   (run by agent-deploy.sh)
# The daemon and the chat app use ALSA directly (no PipeWire client was found on the robot, 2026-12-10), so masking these
# user units changes nothing they need. undo unmasks them. Placement: Reachy-only body hook. Upstream: none.
KIT="${KIT:-$HOME/maipai-agent}"
. "$(dirname "${BASH_SOURCE[0]}")/lib-root.sh"
UNITS="pipewire.socket pipewire.service pipewire-pulse.socket pipewire-pulse.service wireplumber.service"
case "${1:-}" in
  apply)
    sys audio apply >/dev/null 2>&1 || { echo "audio: could not mask the user PipeWire units. Check that sudo works for pollen on the robot." >&2; exit 1; }
    systemctl --user stop $UNITS >/dev/null 2>&1
    echo "audio: user PipeWire masked"
    ;;
  undo)
    sys audio undo >/dev/null 2>&1
    echo "audio: user PipeWire unmasked (it starts again at the next login)"
    ;;
  pre-deploy|post-deploy) exit 0 ;;
  *) echo "usage: 15-user-audio-off.sh apply|undo|pre-deploy|post-deploy" >&2; exit 2 ;;
esac
