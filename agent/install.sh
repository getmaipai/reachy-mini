#!/bin/bash
# Install or update the MaiPai interim companion kit on a Reachy Mini Wireless.
#
# Run on a computer that can SSH to the robot as pollen:
#   bash agent/install.sh [robot-host]
# robot-host defaults to reachy-mini.local. It uses ~/.ssh/id_reachy_mini when that file exists; set AGENT_SSH_KEY to pick another key.
# Safe to run again: it updates the files and keeps your agent.env settings.
set -euo pipefail

HOST="${1:-reachy-mini.local}"
HERE="$(cd "$(dirname "$0")" && pwd)"
SSH_OPTS=(-o ConnectTimeout=10)
KEY="${AGENT_SSH_KEY:-${KIT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}}"   # the usual key file name; the key itself is never in the repo
[ -f "$KEY" ] && SSH_OPTS+=(-i "$KEY")

# Pinned sources. Update the hashes when you move a pin.
EYES_REPO="https://github.com/brainwavecollective/reachy-eyes.git"
EYES_COMMIT="79fc35ead731f5bb620020dd1dfec8b16b5afe4b"
# Shared robot code (fall and lift detection): the commit of commons tag bot-host-v0.129.0.
BOT_HOST_COMMIT="841d42a2f38e488080aa7e427b60fd8ce4bca79a"   # tag bot-host-v0.129.0
MODEL_REPO="https://huggingface.co/YannisTevissen/hey-reachy-wakeword/resolve/886d87b870e71da83fcb5894c00a0bcc5cef3b4d"
MODELS="melspectrogram.onnx:ba2b0e0f8b7b875369a2c89cb13360ff53bac436f2895cced9f479fa65eb176f
embedding_model.onnx:70d164290c1d095d1d4ee149bc5e00543250a7316b59f31d056cff7bd3075c1f
hey_reachy.onnx:c948025ea32cf1f437b507e1d6ee98eb02c31bba6a7419b98f12388d807a24fd"
# The name head ("Reachy" heard inside a sentence, for the soft wake word): a small model we train ourselves (docs/dev/agent/name-head.md).
# Fetched, never vendored: set both lines to a release asset URL and its sha256 once a trained model is published; empty means not installed.
NAME_MODEL_URL=""
NAME_MODEL_SUM=""
EXPRESSION_URL="https://raw.githubusercontent.com/sb-ai-lab/EmotiEffLib/8de2d590c5d6174cd6c381848db64da54daff46f/models/affectnet_emotions/onnx/enet_b0_8_best_vgaf.onnx"
EXPRESSION_SUM="fa07e841fd06c7a67ee651ea4e6e4a3a2bb5695f47b37a7da50492526f59c898"

echo "1/4 Checking SSH to pollen@$HOST"
if ! ssh "${SSH_OPTS[@]}" "pollen@$HOST" true; then
  echo "Could not reach pollen@$HOST over SSH. Check the robot is on and on your network, and that your SSH key is on the robot."
  exit 1
fi

echo "2/4 Copying the agent files"
ssh "${SSH_OPTS[@]}" "pollen@$HOST" 'bash -s' < "$HERE/migrate.sh"
ssh "${SSH_OPTS[@]}" "pollen@$HOST" "mkdir -p ~/maipai-agent/models"
scp -q "${SSH_OPTS[@]}" "$HERE/thermal_shed.py" "$HERE/overheard_keeper.py" "$HERE/self_voice.py" "$HERE/safety_alarm.py" "$HERE/agent_service.py" "$HERE/lively_extras.py" "$HERE/smile_reflex.py" "$HERE/expression_model.py" "$HERE/shared_look_runner.py" "$HERE/stare_watch.py" "$HERE/hand_gestures.py" "$HERE/motor_guard.py" "$HERE/startup_lockout.py" "$HERE/wake_bearing.py" "$HERE/humane_move.py" "$HERE/handling_watch.py" "$HERE/speaker.py" "$HERE/sound_out.py" "$HERE/motion_gate.py" "$HERE/sleep_sound.py" "$HERE/owner_volume.py" "$HERE/wake_listener.py" "$HERE/wake_stats.py" "$HERE/notify_gesture.py" "$HERE/media_words.py" "$HERE/home_report.py" "$HERE/home_pulse.py" "$HERE/offline_alerts.py" "$HERE/announce.py" "$HERE/wake_first.py" "$HERE/reply_listen.py" "$HERE/body_features.py" "$HERE/posture.py" "$HERE/home_client.py" "$HERE/home_body.py" "$HERE/home_gestures.py" "$HERE/home_hold.py" "$HERE/head_control.py" "$HERE/stall_watch.py" "$HERE/gaze.py" "$HERE/camera_light.py" "$HERE/care_mood_unit.py" "$HERE/dashboard_link.py" "$HERE/daemon_link.py" "$HERE/home_channel.py" "$HERE/home_pair.py" "$HERE/home_ports.py" "$HERE/survey.py" "$HERE/home_survey.py" "$HERE/home_clips.py" "$HERE/local_commands.py" "$HERE/local-commands.lock" "$HERE/local-commands-setup.sh" "$HERE/clip_rules.py" "$HERE/app_status.py" "$HERE/discovery.py" "$HERE/link_watchdog.py" "$HERE/agent_api.py" "$HERE/run.sh" "$HERE/stare_feed.py" "$HERE/stare_worker.py" "$HERE/stare-setup.sh" \
  "$HERE/default-volume.sh" "$HERE/mic-firmware.sh" "$HERE/camera-color.sh" "$HERE/move-clock.sh" "$HERE/governor.sh" "$HERE/governed_daemon.py" "$HERE/joint_limits.py" "$HERE/check.sh" "$HERE/silent-start.sh" "$HERE/brain-mode.sh" "$HERE/scan-default-migrate.sh" "$HERE/agent.env.example" "$HERE/requirements.lock" "pollen@$HOST:maipai-agent/"
scp -qr "${SSH_OPTS[@]}" "$HERE/clips" "$HERE/data" "pollen@$HOST:maipai-agent/"   # the recorded lines, said with no network

echo "3/4 Setting up on the robot (eyes library, wake word models, boot jobs)"
ssh "${SSH_OPTS[@]}" "pollen@$HOST" \
  "EYES_REPO='$EYES_REPO' EYES_COMMIT='$EYES_COMMIT' BOT_HOST_COMMIT='$BOT_HOST_COMMIT' MODEL_REPO='$MODEL_REPO' MODELS='$MODELS' NAME_MODEL_URL='$NAME_MODEL_URL' NAME_MODEL_SUM='$NAME_MODEL_SUM' EXPRESSION_URL='$EXPRESSION_URL' EXPRESSION_SUM='$EXPRESSION_SUM' bash -s" <<'REMOTE'
set -euo pipefail
KIT="$HOME/maipai-agent"
cd "$KIT"
chmod +x local-commands-setup.sh run.sh default-volume.sh mic-firmware.sh camera-color.sh move-clock.sh governor.sh check.sh silent-start.sh brain-mode.sh stare-setup.sh
[ -f agent.env ] || cp agent.env.example agent.env
bash "$KIT/scan-default-migrate.sh"
mkdir -p originals
[ -e originals/startup_settings.json ] || { [ ! -e "$HOME/.config/reachy_mini/conversation_app/startup_settings.json" ] || cp -p "$HOME/.config/reachy_mini/conversation_app/startup_settings.json" originals/startup_settings.json; }
[ -e originals/crontab ] || crontab -l > originals/crontab 2>/dev/null || true

if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv || { echo "Could not create a Python venv. Install python3-venv on the robot, then run install.sh again."; exit 1; }
fi
if [ ! -d eyes-lib/.git ]; then
  git clone -q "$EYES_REPO" eyes-lib
fi
git -C eyes-lib fetch -q origin
git -C eyes-lib checkout -q "$EYES_COMMIT"
.venv/bin/pip install -q -r requirements.lock
.venv/bin/pip install -q --no-deps ./eyes-lib
.venv/bin/pip install -q --no-deps "https://github.com/getmaipai/commons/archive/$BOT_HOST_COMMIT.tar.gz#subdirectory=bot-host"
# The motion governor runs inside Pollen's daemon, so the shared package goes into the daemon's Python too.
/venvs/mini_daemon/bin/python -m pip install -q --no-deps --force-reinstall "https://github.com/getmaipai/commons/archive/$BOT_HOST_COMMIT.tar.gz#subdirectory=bot-host"
/venvs/apps_venv/bin/python -m pip install -q --no-deps --force-reinstall "https://github.com/getmaipai/commons/archive/$BOT_HOST_COMMIT.tar.gz#subdirectory=bot-host"   # the body process runs here and imports head_control
# The smile model runs in the body process too; add the pinned runtime only when Pollen's apps Python has none.
/venvs/apps_venv/bin/python -c "import onnxruntime" 2>/dev/null || /venvs/apps_venv/bin/python -m pip install -q onnxruntime==1.32.0

echo "$MODELS" | while IFS=: read -r name sum; do
  if [ -f "models/$name" ] && echo "$sum  models/$name" | sha256sum -c --quiet 2>/dev/null; then
    continue
  fi
  curl -sfL --connect-timeout 10 --max-time 300 -o "models/$name.part" "$MODEL_REPO/$name" || { echo "Could not download $name. Check the robot's internet connection, then run install.sh again."; exit 1; }
  if ! echo "$sum  models/$name.part" | sha256sum -c --quiet; then
    rm -f "models/$name.part"
    echo "$name did not match its pinned checksum, so it was not installed. Report this as a kit bug."
    exit 1
  fi
  mv "models/$name.part" "models/$name"
done

# HUM-72: the smile model (EmotiEffLib enet_b0_8, Apache-2.0), read only on the robot. Same pin-and-check as above.
if ! echo "$EXPRESSION_SUM  models/expression.onnx" | sha256sum -c --quiet 2>/dev/null; then
  curl -sfL --connect-timeout 10 --max-time 300 -o models/expression.onnx.part "$EXPRESSION_URL" || { echo "Could not download the smile model. Check the robot's internet connection, then run install.sh again."; exit 1; }
  if ! echo "$EXPRESSION_SUM  models/expression.onnx.part" | sha256sum -c --quiet; then
    rm -f models/expression.onnx.part
    echo "The smile model did not match its pinned checksum, so it was not installed. Report this as a kit bug."
    exit 1
  fi
  mv models/expression.onnx.part models/expression.onnx
fi

# The name head, only when a pinned source is set above. Same pin-and-check as the smile model.
if [ -n "$NAME_MODEL_URL" ]; then
  if ! echo "$NAME_MODEL_SUM  models/reachy_name.onnx" | sha256sum -c --quiet 2>/dev/null; then
    curl -sfL --connect-timeout 10 --max-time 300 -o models/reachy_name.onnx.part "$NAME_MODEL_URL" || { echo "Could not fetch the name model. Check the robot's internet connection, then run install.sh again."; exit 1; }
    if ! echo "$NAME_MODEL_SUM  models/reachy_name.onnx.part" | sha256sum -c --quiet; then
      rm -f models/reachy_name.onnx.part
      echo "The name model did not match its pinned checksum, so it was not installed. Report this as a kit bug."
      exit 1
    fi
    mv models/reachy_name.onnx.part models/reachy_name.onnx
  fi
fi

# Offline commands, when agent.env switches them on.
bash local-commands-setup.sh

# Look to wake is on unless agent.env switches it off. A failed download never stops the install.
if ! grep -Eq '^AGENT_WAKE_STARE="?0' "$KIT/agent.env"; then
  bash "$KIT/stare-setup.sh" || echo "Look to wake was not set up. Check the robot's internet connection, then run bash ~/maipai-agent/stare-setup.sh."
fi

# Replace any earlier copy of the eyes service and its boot jobs.
pkill -f "^.venv/bin/python eyes_service" 2>/dev/null || true
pkill -f "maipai-agent/agent_service.py" 2>/dev/null || true
pkill -f "maipai-agent/wake_listener.py" 2>/dev/null || true
pkill -f "maipai-agent/home_client.py" 2>/dev/null || true
( crontab -l 2>/dev/null | grep -v -E "eyes_service|default-volume|maipai-agent" || true
  echo "@reboot $KIT/run.sh"
  echo "*/5 * * * * $KIT/run.sh"
  echo "@reboot $KIT/default-volume.sh >> $KIT/volume.log 2>&1"
  echo "@reboot $KIT/governor.sh apply >> $KIT/agent.log 2>&1"
  echo "*/5 * * * * $KIT/governor.sh apply >> $KIT/agent.log 2>&1"
) | crontab -
if grep -Eq '^AGENT_BRAIN_MODE="?home' "$KIT/agent.env"; then
  bash "$KIT/brain-mode.sh" home
elif grep -Eq '^AGENT_BRAIN_MODE="?agent' "$KIT/agent.env"; then
  bash "$KIT/brain-mode.sh" agent
elif grep -q '^AGENT_BRAIN_MODE=spark' "$KIT/agent.env"; then
  # brain-mode.sh reads the old word and writes agent.
  bash "$KIT/brain-mode.sh" spark
else
  bash "$KIT/brain-mode.sh" stock
fi
REMOTE

echo "4/4 Checking the kit started"
sleep 4
if ssh "${SSH_OPTS[@]}" "pollen@$HOST" "pgrep -f maipai-agent/agent_service.py >/dev/null"; then
  echo "Done. The kit runs on $HOST. Its log is ~/maipai-agent/agent.log on the robot."
else
  echo "The kit did not start. Read ~/maipai-agent/agent.log on the robot for the reason."
  exit 1
fi
