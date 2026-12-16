#!/usr/bin/env bash
# Intent: keep this repo inside its boundary (AGENTS.md hard rules). Zero model tokens.
# Fails when (1) a Python file under host/ imports a MaiPai module other than maipai_body and maipai_bot_host (never Home, never another bot),
# (2) host/pyproject.toml depends on a MaiPai package other than the pinned maipai-bot-host (and not pinned to the commit of a bot-host tag, with the tag named in a comment on the same line; a bare tag URL is refused),
# (3) a tracked file under host/maipai_body looks like Home feature logic (household, identity, other devices) and is not on the debt list.
# (4) duplication: a tracked file under host/maipai_body whose path is a commons bot-host module (scripts/shared-modules.txt), or a docs page that is a
# commons bot-host docs page (scripts/shared-docs.txt), is a copy of shared work and must go (use the pinned package; its pages come from bot-host/docs).
# The debt list (docs/design/boundary-debt.txt, repo-relative paths) holds the old modules and pages still waiting to leave; it may only shrink. A missing list is empty.
set -eu
cd "$(dirname "$0")/.."
DEBT=docs/design/boundary-debt.txt
bad=0
say() { echo "$1" >&2; bad=1; }
QUESTIONS="Ask three questions: does it need this robot's body or the loop to talk through it (stay here)? is it the same for every bot (shared host code: commons bot-host)? is it about the household, other devices or policy (Home)? See AGENTS.md."
# Modules of this repo that may be imported besides the main module: one name per line in docs/design/boundary-modules.txt (a bot with extra packages in host/).
ALLOWED="maipai_body|maipai_bot_host"
if [ -f docs/design/boundary-modules.txt ]; then
  while IFS= read -r m; do case "$m" in ''|'#'*) ;; *) ALLOWED="$ALLOWED|$m";; esac; done < docs/design/boundary-modules.txt
fi
# (1) imports
while IFS= read -r f; do
  [ -f "$f" ] || continue
  hit="$(grep -nE '^[[:space:]]*(from|import)[[:space:]]+maipai_[A-Za-z0-9_]+' "$f" | grep -vE "(from|import)[[:space:]]+($ALLOWED)([^A-Za-z0-9_]|\$)" | head -1 || true)"
  [ -z "$hit" ] || say "boundary: $f imports another MaiPai module ($hit). Only maipai_body, the pinned maipai_bot_host and the modules in docs/design/boundary-modules.txt are allowed; shared code belongs in commons bot-host."
done < <(git ls-files -co --exclude-standard host 2>/dev/null | grep '\.py$' || true)
# (2) dependencies
if [ -f host/pyproject.toml ]; then
  while IFS= read -r line; do
    case "$line" in
      *maipai-bot-host*) if ! printf '%s' "$line" | grep -qE '@[0-9a-f]{40}[^#]*#.*bot-host-v[0-9]'; then say "boundary: host/pyproject.toml pins maipai-bot-host in a form that is not allowed ($line). Pin the 40-character commit of the tag and name the tag in a comment on the same line: maipai-bot-host @ git+https://github.com/getmaipai/commons@<40-character commit>#subdirectory=bot-host,  # pinned to the commit of tag bot-host-vX.Y.Z (a tag can move, a commit cannot)"; fi ;;
      *maipai-reachy-mini*) ;;
      *) say "boundary: host/pyproject.toml depends on another MaiPai package ($line). Only the pinned maipai-bot-host is allowed.";;
    esac
  done < <(grep -E '"maipai-[A-Za-z0-9._-]+' host/pyproject.toml | grep -vE '^[[:space:]]*(name|description)[[:space:]]*=' || true)
fi
# (3) Home feature logic
PATTERN='(/vision/|presence_watch|companion|announce|routines|speaker_evidence|speaker_fusion|voiceprint|owner_levels|ambient_vision|person_tracker|/dashboard/|watch_mode|monitor_mode|recogni|identity|mqtt|homeassistant|home_assistant)'
while IFS= read -r f; do
  case "$f" in host/tests/*) continue;; esac
  grep -qxF "$f" "$DEBT" 2>/dev/null && continue
  say "boundary: $f looks like Home feature logic and is not on the debt list. $QUESTIONS"
done < <(git ls-files -co --exclude-standard host/maipai_body 2>/dev/null | grep -E "$PATTERN" || true)
# (4) duplicated shared modules and docs pages
if [ -f scripts/shared-modules.txt ]; then
  while IFS= read -r rel; do
    case "$rel" in ''|'#'*) continue;; esac
    f="host/maipai_body/$rel"
    git ls-files -co --exclude-standard --error-unmatch "$f" >/dev/null 2>&1 || continue
    grep -qxF "$f" "$DEBT" 2>/dev/null && continue
    say "boundary: $f duplicates a commons bot-host module (maipai_bot_host/$rel). Delete it and import the shared one, or if this robot truly needs a different body, rename it and keep only the body-specific part. Commons first: see AGENTS.md. Waiting removals go on the debt list."
  done < scripts/shared-modules.txt
fi
if [ -f scripts/shared-docs.txt ]; then
  while IFS= read -r rel; do
    case "$rel" in ''|'#'*) continue;; esac
    f="docs/$rel"
    git ls-files -co --exclude-standard --error-unmatch "$f" >/dev/null 2>&1 || continue
    grep -qxF "$f" "$DEBT" 2>/dev/null && continue
    say "boundary: $f is a copy of a shared commons page (bot-host/docs/$rel). Delete it: shared pages are published from commons with this robot's name filled in. Keep only pages true for this robot alone, under another name."
  done < scripts/shared-docs.txt
fi
[ $bad -eq 0 ] && echo "boundary: ok"
exit $bad
