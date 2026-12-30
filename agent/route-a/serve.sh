#!/usr/bin/env bash
# Intent: run the interim front that lets Pollen's conversation app talk to Local Mini, on loopback, and reach the robot through a reverse SSH tunnel.
# Usage: bash agent/route-a/serve.sh start|stop|status      (run on the nearby computer; needs `bash scripts/host-deploy.sh mini` first)
# Placement: robot-only interim; retired when Local Mini moves to our host. Rollback: serve.sh stop (then `app-endpoint hosted`).
set -u
PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"   # the dashboard starts this with a short PATH
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV PYTHONSAFEPATH   # the dashboard runs on another Python; the front has its own
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
. "$HERE/pins.env"
BASE="${MAIPAI_REACHY_HOST_DIR:-$HOME/.local/share/maipai-reachy-host}/route-a"
MINI="${MAIPAI_REACHY_HOST_DIR:-$HOME/.local/share/maipai-reachy-host}/mini"
VENV="$BASE/venv"; RUN="$BASE/run"; mkdir -p "$RUN"
ROBOT="${MAIPAI_ROBOT_HOST:-reachy-mini.local}"
KEY="${AGENT_SSH_KEY:-$HOME/.ssh/id_reachy_mini}"
[ -f "$KEY" ] || { for _k in "$HOME/.ssh/id_ed25519"; do [ -f "$_k" ] && KEY="$_k" && break; done; }   # the first key that exists
alive() { [ -f "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null; }
port_open() { python3 -I -c "import socket,sys;s=socket.socket();s.settimeout(1);sys.exit(0 if s.connect_ex(('127.0.0.1',$FRONT_PORT))==0 else 1)"; }
pause() { perl -e "select(undef,undef,undef,1)"; }
install_front() {
  [ -x "$VENV/bin/speech-to-speech" ] && return 0
  command -v uv >/dev/null || { echo "serve: uv is missing. Install it from https://docs.astral.sh/uv/ and run this again."; exit 1; }
  uv venv --python 3.12 "$VENV" -q && uv pip install -q --python "$VENV/bin/python" "speech-to-speech[$S2S_EXTRAS] @ git+https://github.com/huggingface/speech-to-speech@$S2S_COMMIT" \
    || { echo "serve: the front did not install. Check network access, then run it again."; exit 1; }
}
case "${1:-}" in
  start)
    install_front
    SRV="$(ls "$MINI/stack/runtime"/llama-*/llama-server 2>/dev/null | head -1)"; MODEL="$(ls "$MINI/stack/model"/*.gguf 2>/dev/null | head -1)"
    [ -x "$SRV" ] && [ -n "$MODEL" ] || { echo "serve: Local Mini is not installed. Run: bash scripts/host-deploy.sh mini, then start again."; exit 1; }
    if ! alive "$RUN/llm.pid"; then
      nohup "$SRV" -m "$MODEL" --host 127.0.0.1 --port "$MINI_LLM_PORT" -c "$MINI_LLM_CTX" --no-webui --jinja --reasoning off -ngl all > "$RUN/llm.log" 2>&1 &
      echo $! > "$RUN/llm.pid"
    fi
    for _ in $(seq 1 60); do curl -sf -m2 "$MINI_LLM_URL/models" >/dev/null && break; pause; done
    curl -sf -m3 "$MINI_LLM_URL/models" >/dev/null || { echo "serve: Local Mini's model server did not answer at $MINI_LLM_URL. Read $RUN/llm.log."; exit 1; }
    if ! alive "$RUN/shape.pid"; then
      nohup "$VENV/bin/python" "$HERE/mini_shape.py" "$SHAPE_PORT" "${MINI_LLM_URL%/v1}" > "$RUN/shape.log" 2>&1 &
      echo $! > "$RUN/shape.pid"
    fi
    for _ in $(seq 1 20); do curl -sf -m2 "$SHAPE_URL/models" >/dev/null && break; pause; done
    curl -sf -m3 "$SHAPE_URL/models" >/dev/null || { echo "serve: the request shaper did not answer at $SHAPE_URL. Read $RUN/shape.log."; exit 1; }
    if ! alive "$RUN/front.pid"; then
      [ -f "$BASE/warm" ] || echo "serve: first start on this computer, so the front downloads its models from the network now; later starts run offline."
      HF_HUB_OFFLINE="${S2S_OFFLINE:-$([ -f "$BASE/warm" ] && echo 1 || echo 0)}" HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 nohup "$VENV/bin/speech-to-speech" serve --host 127.0.0.1 --port "$FRONT_PORT" \
        --stt "$S2S_STT" --tts "$S2S_TTS" --llm_backend chat-completions --model_name "$MINI_LLM_MODEL" \
        --responses_api_base_url "$SHAPE_URL" --responses_api_api_key none > "$RUN/front.log" 2>&1 &
      echo $! > "$RUN/front.pid"
    fi
    for _ in $(seq 1 120); do port_open && break; alive "$RUN/front.pid" || { echo "serve: the front stopped while starting. Read $RUN/front.log."; exit 1; }; pause; done
    port_open || { echo "serve: the front did not open port $FRONT_PORT in 2 minutes. Read $RUN/front.log."; exit 1; }
    for _try in 1 2 3 4 5 6 7 8; do   # the robot can still hold the old forward for a few seconds after a stop; retry until one stays up
      alive "$RUN/tunnel.pid" && break
      nohup ssh -N -i "$KEY" -o IdentitiesOnly=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=10 -o ServerAliveCountMax=3 \
        -R "127.0.0.1:$FRONT_PORT:127.0.0.1:$FRONT_PORT" "pollen@$ROBOT" > "$RUN/tunnel.log" 2>&1 &
      echo $! > "$RUN/tunnel.pid"
      pause; pause; pause
    done
    alive "$RUN/tunnel.pid" || { echo "serve: the tunnel to $ROBOT did not stay up. Read $RUN/tunnel.log (is the key $KEY right? set AGENT_SSH_KEY)."; exit 1; }
    echo "serve: front up on 127.0.0.1:$FRONT_PORT, tunnel to $ROBOT (robot sees it at 127.0.0.1:$FRONT_PORT)"
    ;;
  stop)
    for n in tunnel front shape llm; do
      if alive "$RUN/$n.pid"; then
        kill "$(cat "$RUN/$n.pid")" 2>/dev/null
        for _ in $(seq 1 30); do alive "$RUN/$n.pid" || break; pause; done   # wait until it is really gone
        alive "$RUN/$n.pid" && kill -9 "$(cat "$RUN/$n.pid")" 2>/dev/null
      fi
      rm -f "$RUN/$n.pid"
    done
    echo "serve: stopped"
    ;;
  status)
    F=down; T=down
    alive "$RUN/front.pid" && port_open && F=up
    alive "$RUN/tunnel.pid" && T=up
    echo "front=$F tunnel=$T port=$FRONT_PORT"
    [ "$F" = up ] && [ "$T" = up ]
    ;;
  *) echo "Usage: bash agent/route-a/serve.sh start|stop|status"; exit 2 ;;
esac
