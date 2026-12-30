#!/usr/bin/env bash
# Publish a signed Reachy Mini wheel and wheelhouse release after owner confirmation.
# Usage: scripts/publish-release.sh vX.Y.Z
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
TAG="${1:-}"
[[ "$TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "Usage: $0 vX.Y.Z" >&2; exit 2; }
shift
[[ "$#" -eq 0 ]] || { echo "Usage: $0 vX.Y.Z" >&2; exit 2; }
# Release rule (decision 0005): The host code (host/) is never published until the owner says it is ready.
# The owner adds "<tag> Owner-approved: <date>" to release-approval.txt. the agent needs no release.
grep -qE "^${TAG} Owner-approved: [0-9]{4}-[0-9]{2}-[0-9]{2}" release-approval.txt 2>/dev/null || {
  echo "Refusing to publish $TAG: the owner has not approved this release. The host code (host/) is not available yet; add '$TAG Owner-approved: <date>' to release-approval.txt only when the owner says it is ready." >&2
  exit 1
}
ITEM="maipai-release-signing-key"
SSL=/opt/homebrew/bin/openssl
[[ -x "$SSL" ]] || { echo "Homebrew OpenSSL is missing; run: brew install openssl" >&2; exit 1; }

if ! security find-generic-password -s "$ITEM" >/dev/null 2>&1; then
  echo "First release on this Mac: creating the signing key in the Keychain item $ITEM."
  KEYDIR="$(mktemp -d)"; chmod 700 "$KEYDIR"
  trap 'rm -rf "$KEYDIR"' EXIT
  "$SSL" genpkey -algorithm ed25519 -out "$KEYDIR/key.pem"
  # Read the fresh PEM through a descriptor and hand it to the Keychain tool on stdin, so no copy of the key
  # sits in argv where another process can read it with ps. Plain security add-generic-password -s ITEM -a maipai -w /dev/fd/3 stores the path text rather than the key, so the value rides stdin below. Hex keeps the PEM on one line, and scripts/signing-key.sh turns the hex back into the PEM when it reads the item.
  KEY_HEX="$(xxd -ps /dev/fd/3 3<"$KEYDIR/key.pem" | tr -d '\n')"
  [[ -n "$KEY_HEX" ]] || { echo "The generated key file $KEYDIR/key.pem is empty; run again." >&2; exit 1; }
  printf 'add-generic-password -s %s -a maipai -w %s\n' "$ITEM" "$KEY_HEX" | security -i >/dev/null  # -w gets the hex on stdin, the way -w /dev/fd/3 gets a file
  rm -rf "$KEYDIR"
fi

gh auth status >/dev/null 2>&1 || gh auth login --git-protocol https --web

[[ -z "$(git status --porcelain)" ]] || { echo "The Reachy Mini checkout has uncommitted changes; commit or discard them, then run again." >&2; exit 1; }
git fetch -q origin main
[[ "$(git rev-parse HEAD)" == "$(git rev-parse origin/main)" ]] || { echo "Local main is not the same as origin/main; push or pull first." >&2; exit 1; }

bash scripts/cut-release.sh "$TAG" --signing-key "keychain:$ITEM"
STAGE="$ROOT/dist/reachy-mini-release/$TAG-final"
NOTES="$ROOT/dist/reachy-mini-release/$TAG-notes.md"
PUB="$ROOT/dist/reachy-mini-release/$TAG-release-public.pem"

echo
echo "Ready to publish $TAG to getmaipai/reachy-mini with these assets:"
ls -1 "$STAGE"
read -r -p "Publish now? Type yes: " ANSWER
[[ "$ANSWER" == "yes" ]] || { echo "Not published. Nothing was uploaded; the staged files are in $STAGE."; exit 0; }

gh release create "$TAG" --repo getmaipai/reachy-mini --title "MaiPai for Reachy Mini $TAG" --notes-file "$NOTES" "$STAGE"/*

echo
echo "Published $TAG to getmaipai/reachy-mini."
echo "Public key ($PUB):"
cat "$PUB"
