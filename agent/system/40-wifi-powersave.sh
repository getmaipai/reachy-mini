#!/bin/bash
# Intent: turn Wi-Fi power save off for the robot's wlan0 (brcmfmac logs "power save enabled" at boot; L-02-37 saw 3 to 10 percent loss with it on).
# Usage: 40-wifi-powersave.sh apply | undo | status | pre-deploy | post-deploy   (run by agent-deploy.sh)
# apply writes a NetworkManager default (conf.d drop-in, wifi.powersave = 2 means off), sets the same on each saved Wi-Fi profile,
# and reapplies the active one without disconnecting. undo removes the drop-in and puts the profiles back to the default (0).
# Honest limit: turning power save off did not cure the stalls on another robot (L-02-18); this removes one cause, not the whole class.
# Placement: Reachy-only body hook. Upstream: none.
KIT="${KIT:-$HOME/maipai-agent}"
. "$(dirname "${BASH_SOURCE[0]}")/lib-root.sh"
DROPIN=/etc/NetworkManager/conf.d/zz-maipai-wifi-powersave.conf
wifi_profiles() { nmcli -t -f NAME,TYPE connection show | awk -F: '$2=="802-11-wireless"{print $1}'; }
reapply() { nmcli device reapply wlan0 >/dev/null 2>&1; }
case "${1:-}" in
  apply)
    sys wifi-powersave apply >/dev/null 2>&1 || { echo "wifi: the helper could not turn power save off. Check that maipai-system is installed on the robot." >&2; exit 1; }
    reapply
    bad="$(wifi_profiles | while IFS= read -r n; do case "$(nmcli -g 802-11-wireless.powersave connection show "$n")" in disable|2|"2 (disable)") ;; *) echo "$n" ;; esac; done)"
    [ -z "$bad" ] || { echo "wifi: power save is not off on: $bad. Check with: nmcli -g 802-11-wireless.powersave connection show NAME" >&2; exit 1; }
    echo "wifi: power save off (profiles and default)"
    ;;
  undo)
    sys wifi-powersave undo >/dev/null 2>&1
    reapply
    echo "wifi: power save back to the default"
    ;;
  status) wifi_profiles | while IFS= read -r n; do echo "$n powersave=$(nmcli -g 802-11-wireless.powersave connection show "$n")"; done; ls "$DROPIN" 2>&1 ;;
  pre-deploy|post-deploy) exit 0 ;;
  *) echo "usage: 40-wifi-powersave.sh apply|undo|status|pre-deploy|post-deploy" >&2; exit 2 ;;
esac
