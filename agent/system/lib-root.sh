#!/bin/bash
# Intent: one way for every system hook to do root work: through the one narrow helper when it is installed, else through the kit's copy of the same helper under the old grant.
# Usage: . "$KIT/system/lib-root.sh"; sys journal apply        (sourced by the hooks; not a hook itself)
# Once the helper is installed, `sudo -n` never runs anything else, so the broad grant can be taken away (slice 6).
# Placement: Reachy-only. Upstream: none.
HELPER="${MAIPAI_HELPER_PATH:-/usr/local/sbin/maipai-system}"
# The same command sys runs, as text, for a line that runs later (a revert timer, a boot entry).
helper_cmd() { if [ -x "$HELPER" ]; then echo "sudo -n $HELPER"; else echo "sudo -n bash $_HERE/maipai-system"; fi; }
_HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"   # the folder this file is in: the kit, or the folder a deploy stages it in
sys() {
  if [ -x "$HELPER" ]; then sudo -n "$HELPER" "$@"; else sudo -n bash "$_HERE/maipai-system" "$@"; fi
}
