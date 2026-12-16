#!/usr/bin/env bash
# Build and stage the Reachy Mini wheel, aarch64 wheelhouse, and SHA-256 checksums.
# This script never creates, pushes, or uploads a release.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
  echo "usage: $0 <release-tag> [release-stage-directory]" >&2
  exit 2
fi
TAG="$1"
if [[ ! "$TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+([.-][0-9A-Za-z.-]+)?$ ]]; then
  echo "invalid release tag: $TAG; use v<major>.<minor>.<patch> with an optional prerelease suffix" >&2
  exit 2
fi
VERSION="${TAG#v}"
PACKAGE_VERSION="$(sed -n 's/^version = "\([^"]*\)"$/\1/p' host/pyproject.toml | head -1)"
if [ "$VERSION" != "$PACKAGE_VERSION" ]; then
  echo "release tag $TAG does not match host version $PACKAGE_VERSION; use v$PACKAGE_VERSION or update the package version first" >&2
  exit 1
fi

STAGE="${2:-dist/reachy-mini-release/$TAG}"
rm -rf "$STAGE"
mkdir -p "$STAGE"
STAGE="$(cd "$STAGE" && pwd)"
# host/pyproject.toml includes the vendored spec and its robot asset pins in the wheel.
(cd host && uv build --wheel --no-create-gitignore --out-dir "$STAGE")
WHEEL="$STAGE/maipai_reachy_mini-$VERSION-py3-none-any.whl"
if [ ! -f "$WHEEL" ]; then
  echo "expected pure Python wheel not found: $WHEEL; check host/pyproject.toml and rebuild" >&2
  exit 1
fi
DIST_INFO_VERSION="$(python3 - "$WHEEL" <<'PY'
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1]) as wheel:
    metadata_path = next(name for name in wheel.namelist() if name.endswith(".dist-info/METADATA"))
    metadata = wheel.read(metadata_path).decode()
print(next(line.partition(": ")[2] for line in metadata.splitlines() if line.startswith("Version: ")))
PY
)"
if [ "$DIST_INFO_VERSION" != "$VERSION" ]; then
  echo "wheel metadata version $DIST_INFO_VERSION does not match release version $VERSION; fix the package version and rebuild" >&2
  exit 1
fi
(cd "$STAGE" && shasum -a 256 "$(basename "$WHEEL")" > "$(basename "$WHEEL").sha256")
scripts/build-wheelhouse.sh "$VERSION" "$STAGE"
WHEELHOUSE="$STAGE/maipai_reachy_mini-$VERSION-wheelhouse-aarch64-cp312.tar"
(cd "$STAGE" && shasum -a 256 "$(basename "$WHEEL")" "$(basename "$WHEEL").sha256" \
  "$(basename "$WHEELHOUSE")" "$(basename "$WHEELHOUSE").sha256" > SHA256SUMS)
echo "Staged release assets in $STAGE:"
ls -1 "$STAGE"
echo "No release was pushed or uploaded. Run scripts/cut-release.sh $TAG --signing-key PATH|keychain:ITEM to stage a signed release."
