#!/usr/bin/env bash
# Say whether the kit files on the robot match agent/ in this repo.
# Usage: scripts/robot-drift.sh [robot-host]     (it uses ~/.ssh/id_reachy_mini if present, else AGENT_SSH_KEY)
# Prints one line per file and exits 1 when any file differs. A change made on
# the robot is not done until this prints "robot matches the repo".
set -u
HOST="${1:-reachy-mini.local}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SSH=(ssh -o ConnectTimeout=8 -o BatchMode=yes)
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
[ -f "$KEY" ] && SSH+=(-i "$KEY")
bad=0
# Preliminary probe: one line up front when the robot does not answer, instead of a DIFF line per kit file.
if ! "${SSH[@]}" "pollen@$HOST" true 2>/dev/null; then
  echo "unreachable $HOST (no ssh answer within 8 s): check that the robot is on and on this network, or pass its host with scripts/robot-drift.sh <host>, then run again"
  exit 1
fi
# The system hooks reach the robot through scripts/agent-deploy.sh, not install.sh, so they are checked here too.
for f in $(cd "$ROOT/agent" && ls system/*.sh system/*.nft 2>/dev/null); do
  if "${SSH[@]}" "pollen@$HOST" "cat ~/maipai-agent/$f" 2>/dev/null | cmp -s - "$ROOT/agent/$f"; then
    echo "same  $f"
  else
    echo "DIFF  $f (robot differs from agent/$f: copy the robot's change into the repo, or redeploy with scripts/agent-deploy.sh)"
    bad=1
  fi
done
for f in system/maipai-guest-dispatch agent_service.py safety_alarm.py motor_guard.py startup_lockout.py wake_bearing.py humane_move.py handling_watch.py speaker.py sound_out.py motion_gate.py sleep_sound.py owner_volume.py wake_listener.py wake_stats.py notify_gesture.py home_report.py capabilities.txt offline_alerts.py announce.py wake_first.py reply_listen.py body_features.py posture.py home_client.py home_body.py home_gestures.py home_hold.py head_control.py gaze.py dashboard_link.py daemon_link.py home_channel.py home_pair.py home_ports.py data/robot-network.json data/pollen.json survey.py home_survey.py home_clips.py local_commands.py clip_rules.py app_status.py discovery.py link_watchdog.py agent_api.py brain-mode.sh silent-start.sh default-volume.sh mic-firmware.sh camera-color.sh move-clock.sh governor.sh governed_daemon.py joint_limits.py check.sh run.sh stare_feed.py stare_worker.py stare_watch.py stare-setup.sh requirements.lock local-commands.lock local-commands-setup.sh camera_light.py care_mood_unit.py expression_model.py hand_gestures.py home_pulse.py media_words.py overheard_keeper.py self_voice.py shared_look_runner.py smile_reflex.py thermal_shed.py migrate.sh scan-default-migrate.sh agent.env.example; do
  if "${SSH[@]}" "pollen@$HOST" "cat ~/maipai-agent/$f" 2>/dev/null | cmp -s - "$ROOT/agent/$f"; then
    echo "same  $f"
  else
    echo "DIFF  $f (robot differs from agent/$f: copy the robot's change into the repo, or redeploy)"
    bad=1
  fi
done
# Settings the robot sets that the example file must also list.
for k in $("${SSH[@]}" "pollen@$HOST" "grep -o '^AGENT_[A-Z_]*' ~/maipai-agent/agent.env" 2>/dev/null); do
  grep -q "^$k=" "$ROOT/agent/agent.env.example" || { echo "DIFF  $k is set on the robot but missing from agent/agent.env.example"; bad=1; }
done
# SSH keys only: the sshd drop-in exists on the robot exactly when agent.env asks for it, and then matches the repo file.
KEYS_ON="$("${SSH[@]}" "pollen@$HOST" "grep -Eq '^AGENT_SSH_KEYS_ONLY=\"?1\"?\$' ~/maipai-agent/agent.env && echo 1 || echo 0" 2>/dev/null)"
DROPIN=/etc/ssh/sshd_config.d/00-maipai-keys-only.conf
if [ "$KEYS_ON" = 1 ]; then
  if "${SSH[@]}" "pollen@$HOST" "cat $DROPIN" 2>/dev/null | cmp -s - "$ROOT/agent/system/maipai-keys-only.conf"; then
    echo "same  $DROPIN"
  else
    echo "DIFF  $DROPIN (agent.env turns SSH passwords off but the robot's drop-in is missing or differs: deploy, then check scripts/verify-robot-ssh.sh)"; bad=1
  fi
elif "${SSH[@]}" "pollen@$HOST" "test -e $DROPIN" 2>/dev/null; then
  echo "DIFF  $DROPIN exists but agent.env does not set AGENT_SSH_KEYS_ONLY=1 (set it, or run: bash scripts/agent-deploy.sh --undo 58-ssh-keys-only)"; bad=1
fi
# The name head model is fetched by install.sh from a pinned source: once a hash is pinned, the robot's copy must match it.
PIN="$(sed -n 's/^NAME_MODEL_SUM="\([0-9a-f]\{64\}\)".*/\1/p' "$ROOT/agent/install.sh" | head -1)"
if [ -n "$PIN" ]; then
  HAVE="$("${SSH[@]}" "pollen@$HOST" "sha256sum ~/maipai-agent/models/reachy_name.onnx" 2>/dev/null | cut -d' ' -f1)"
  if [ "$HAVE" = "$PIN" ]; then echo "same  models/reachy_name.onnx"; else echo "DIFF  models/reachy_name.onnx (the robot has ${HAVE:-no copy}, install.sh pins $PIN: run install.sh)"; bad=1; fi
fi
# Root helper: a newer helper in the repo that only the owner can install is waiting, not drift.
WANT_H="$(sed -n 's/^VERSION=\([0-9]*\).*/\1/p' "$ROOT/agent/system/maipai-system" | head -1)"
HAVE_H="$("${SSH[@]}" "pollen@$HOST" "sudo -n /usr/local/sbin/maipai-system version" 2>/dev/null)"
if [ -n "$WANT_H" ] && [ -n "$HAVE_H" ] && [ "$HAVE_H" != "$WANT_H" ]; then
  echo "wait  root helper: the robot has version $HAVE_H, the repo has version $WANT_H. Waiting for the owner to install it (one sudo line; see the deploy output). Not counted as a difference."
fi
[ "$bad" = 0 ] && echo "robot matches the repo" || echo "robot and repo differ: fix before you finish"
exit "$bad"
