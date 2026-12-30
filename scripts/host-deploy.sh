#!/usr/bin/env bash
# Intent: install the host on this computer (the one beside the robot) as a numbered release, keep the one before it, roll back in one command.
# Usage: bash scripts/host-deploy.sh host | mini [tier] | mini --rollback | --rollback | --status
#   mini [tier] install a Local Mini tier (default: the one bot-host recommends for this computer) with bot-host's brain setup; needs `host` first
#   mini --rollback  stop the model server and remove the Mini bundle
#   host        build a release of host/ at this commit into ~/.local/share/maipai-reachy-host/releases/<commit>, point `current` at it
#   --rollback  point `current` back at the release before; the command to run the host is then current/venv/bin/reachy-mini
#   --status    print the current and previous release
# MAIPAI_HOST_HOME moves the install folder. HOST_DEPLOY_BUILD overrides the build command (offline tests).
# Placement: Reachy-only body tooling. Upstream: none.
set -u
cd "$(dirname "$0")/.." || exit 2
BASE="${MAIPAI_HOST_HOME:-$HOME/.local/share/maipai-reachy-host}"
current() { readlink "$BASE/current" 2>/dev/null; }
say_state() { echo "host-deploy: current=$(basename "$(current)" 2>/dev/null || echo none) previous=$(basename "$(readlink "$BASE/previous" 2>/dev/null)" 2>/dev/null || echo none)"; }

case "${1:-}" in
  --status) say_state; exit 0 ;;
  --rollback)
    [ -L "$BASE/previous" ] || { echo "host-deploy: no previous release is kept. Run: bash scripts/host-deploy.sh host"; exit 1; }
    PREV="$(readlink "$BASE/previous")"; CUR="$(current)"
    ln -sfn "$PREV" "$BASE/current"
    if [ -n "$CUR" ]; then ln -sfn "$CUR" "$BASE/previous"; else rm -f "${BASE:?}/previous"; fi
    say_state; exit 0
    ;;
  mini)
    PY="$BASE/current/venv/bin/python"
    [ -x "$PY" ] || { echo "host-deploy: the host is not installed yet. Run: bash scripts/host-deploy.sh host"; exit 1; }
    MINI="$BASE/mini"; mkdir -p "$MINI"
    if [ "${2:-}" = "--rollback" ]; then "$PY" -I scripts/robot/mini_install.py remove "$MINI"; exit $?; fi
    TIER="${2:-$("$PY" -I -c 'import subprocess,sys; from maipai_bot_host.brain_setup import catalog; mem=int(subprocess.run(["sysctl","-n","hw.memsize"],capture_output=True,text=True).stdout or 0)//1048576 if sys.platform=="darwin" else None; print(catalog.recommended_choice(mem))')}"
    "$PY" -I scripts/robot/mini_install.py install "$TIER" "$MINI"; exit $?
    ;;
  host) ;;
  *) echo "host-deploy: usage: bash scripts/host-deploy.sh host | --rollback | --status  "; exit 2 ;;
esac

COMMIT="$(git rev-parse --short HEAD)"
DIRTY=""; [ -n "$(git status --porcelain -- host)" ] && DIRTY="-dirty"
REL="$BASE/releases/$COMMIT$DIRTY"
mkdir -p "$BASE/releases"
# A dirty tree at one commit reuses the same release directory, so it is built every time; a clean commit's release is kept.
if [ ! -d "$REL" ] || [ -n "$DIRTY" ]; then
  mkdir -p "$REL"
  if [ -n "${HOST_DEPLOY_BUILD:-}" ]; then
    RELEASE_DIR="$REL" bash -c "$HOST_DEPLOY_BUILD" || { echo "host-deploy: the build failed."; rm -rf "${REL:?}"; exit 1; }
  else
    ( cd host && UV_PROJECT_ENVIRONMENT="$REL/venv" uv sync --frozen --no-dev --extra reachy --no-editable --reinstall-package maipai-reachy-mini -q ) || { echo "host-deploy: the build failed. Check network access and that uv is installed, then run it again."; rm -rf "${REL:?}"; exit 1; }
  fi
  # uv once reused a cached wheel and shipped old code under a new commit name: refuse a release whose code differs from host/.
  for SP in "$REL"/venv/lib/python3.*/site-packages; do
    [ -d "$SP/maipai_body" ] || continue
    diff -rq --exclude=__pycache__ --exclude=_spec --exclude=robot.example.toml host/maipai_body "$SP/maipai_body" >/dev/null \
      || { echo "host-deploy: the release holds different code from host/ (stale build cache). Deleted it; run host-deploy again."; rm -rf "${REL:?}"; exit 1; }
  done
  printf 'commit=%s%s\nat=%s\n' "$COMMIT" "$DIRTY" "$(date -u +%Y-%m-%dT%H:%MZ)" > "$REL/DEPLOYED"
fi
CUR="$(current)"
if [ "$CUR" != "$REL" ]; then
  [ -n "$CUR" ] && ln -sfn "$CUR" "$BASE/previous"
  ln -sfn "$REL" "$BASE/current"
fi
say_state
echo "host-deploy: ok $(cat "$REL/DEPLOYED" | tr '\n' ' ')"
