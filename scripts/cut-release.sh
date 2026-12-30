#!/usr/bin/env bash
# Stage and sign a Reachy Mini wheel and wheelhouse release. This script never publishes it.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
# shellcheck disable=SC1091
source "$ROOT/scripts/signing-key.sh"

usage() {
  echo "Usage: $0 <tag> --signing-key PATH|keychain:ITEM" >&2
  exit 2
}

TAG="${1:-}"
[[ -n "$TAG" ]] || usage
shift
SIGNING_KEY=""
while (($#)); do
  case "$1" in
    --signing-key) (($# >= 2)) || usage; SIGNING_KEY="$2"; shift 2 ;;
    *) usage ;;
  esac
done
[[ "$TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+([.-][0-9A-Za-z.-]+)?$ ]] || { echo "Invalid release tag '$TAG'; use v<major>.<minor>.<patch> with an optional prerelease suffix." >&2; exit 2; }
[[ -n "$SIGNING_KEY" ]] || { echo "Missing required --signing-key PATH|keychain:ITEM; provide the release signing key and retry." >&2; exit 2; }
VERSION="${TAG#v}"
PACKAGE_VERSION="$(sed -n 's/^version = "\([^"]*\)"$/\1/p' host/pyproject.toml | head -1)"
[[ "$VERSION" == "$PACKAGE_VERSION" ]] || { echo "Release tag $TAG does not match host version $PACKAGE_VERSION; use v$PACKAGE_VERSION or update the package version first." >&2; exit 1; }
if [[ -n "$(git status --porcelain)" ]]; then
  echo "Git tree is dirty; commit or discard all changes, then run cut-release.sh again." >&2
  exit 1
fi

STAGE="$ROOT/dist/reachy-mini-release/$TAG-final"
NOTES="$ROOT/dist/reachy-mini-release/$TAG-notes.md"
PUBLIC_KEY="$ROOT/dist/reachy-mini-release/$TAG-release-public.pem"
# The notes come first: a missing changelog section must stop the run before anything is built or signed.
mkdir -p "$ROOT/dist/reachy-mini-release"
python3 - "$ROOT/CHANGELOG.md" "$VERSION" "$NOTES" <<'PY'
import pathlib, re, sys
source, version, output = map(pathlib.Path, sys.argv[1:])
text = source.read_text()
match = re.search(rf"^## \[{re.escape(str(version))}\] - [^\n]+\n(.*?)(?=^## \[|\Z)", text, re.M | re.S)
if not match:
    raise SystemExit(f"CHANGELOG.md has no section for {version}; add release notes and retry.")
output.write_text(f"# MaiPai for Reachy Mini {version}\n\n" + match.group(1).strip() + "\n")
PY

scripts/prepare-release.sh "$TAG" "$STAGE"
scripts/sign-release-sums.sh --signing-key "$SIGNING_KEY" "$STAGE"

(cd "$STAGE" && shasum -a 256 -c SHA256SUMS)
python3 - "$STAGE" <<'PY'
import pathlib, sys
stage = pathlib.Path(sys.argv[1])
listed = set()
for line in (stage / "SHA256SUMS").read_text().splitlines():
    fields = line.split(None, 1)
    if len(fields) == 2:
        listed.add(fields[1].lstrip("*"))
required = {p.name for p in stage.iterdir() if p.is_file() and p.name not in {"SHA256SUMS", "SHA256SUMS.sig.json"}}
missing = sorted(required - listed)
if missing:
    raise SystemExit("Assets missing from SHA256SUMS: " + ", ".join(missing) + "; rebuild the release.")
PY

resolve_signing_key "$SIGNING_KEY"
mkdir -p "$(dirname "$PUBLIC_KEY")"
openssl pkey -in "$SIGNING_KEY_PATH" -pubout -out "$PUBLIC_KEY"
KEYID="$(openssl pkey -in "$SIGNING_KEY_PATH" -pubout -outform DER | python3 -c 'import hashlib,sys; sys.stdout.write(hashlib.sha256(sys.stdin.buffer.read()[-32:]).hexdigest()[:16])')"

echo "Public key ($PUBLIC_KEY), keyid $KEYID:"
cat "$PUBLIC_KEY"
echo "Release assets (size, sha256):"
while IFS= read -r line; do
  file="${line#*  }"; file="${file#\*}"
  [[ -f "$STAGE/$file" ]] || continue
  printf '%s %s %s\n' "$(wc -c < "$STAGE/$file" | tr -d ' ')" "$line" "$file"
done < "$STAGE/SHA256SUMS"
echo "Publish command (run manually):"
printf 'gh release create %q --repo getmaipai/reachy-mini --title %q --notes-file %q %q/*\n' "$TAG" "MaiPai for Reachy Mini $TAG" "$NOTES" "$STAGE"
