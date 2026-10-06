#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEPS="$ROOT/hardware/ac791n/.deps"
SLOOP="$DEPS/sloop-fm1"
PIN="d691ba7b2d922f1a1f41a3622cffe29ce41c5506"
TOOLROOT="${HOME}/.jieli"

echo "FM-1 B-Boy Hardware Beta 0.1 — macOS setup"
echo "============================================"
echo

for cmd in git python3 curl tar; do
  command -v "$cmd" >/dev/null 2>&1 || { echo "Missing required command: $cmd"; exit 1; }
done

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker Desktop is required because JieLi's pi32v2 toolchain is Linux x86-64 only."
  echo "Install/start Docker Desktop, then run this script again."
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "Docker is installed but not running. Start Docker Desktop, then retry."
  exit 1
fi

mkdir -p "$DEPS"
if [[ ! -d "$SLOOP/.git" ]]; then
  echo "Fetching pinned FM-1 hardware reference (SLOOP)..."
  git clone https://github.com/isod89/sloop-fm1.git "$SLOOP"
fi

git -C "$SLOOP" fetch --quiet origin "$PIN"
git -C "$SLOOP" checkout --quiet --detach "$PIN"
ACTUAL="$(git -C "$SLOOP" rev-parse HEAD)"
[[ "$ACTUAL" == "$PIN" ]] || { echo "Pinned dependency mismatch: $ACTUAL"; exit 1; }
echo "SLOOP hardware reference: $ACTUAL"

if [[ ! -x "$TOOLROOT/toolchain/pi32v2/bin/clang" ]]; then
  echo
  echo "Installing JieLi Linux pi32v2 toolchain to $TOOLROOT ..."
  # Upstream intentionally does not require the executable bit in git.
  bash "$SLOOP/tools/get_toolchain.sh" "$TOOLROOT"
else
  echo "JieLi toolchain already present: $TOOLROOT/toolchain"
fi

echo
echo "Setup complete."
echo "Next: ensure the official M-VAVE V15 FM-1.fwsc is in:"
echo "  $ROOT/hardware/ac791n/reference/FM-1.fwsc"
echo "Then run:"
echo "  ./scripts/build-hardware-beta01-macos.sh"
