#!/usr/bin/env bash
# Stage AF / FM-1_792 review-only build. Same pinned reference arguments as
# the successful Stage AC / FM-1_791 launcher; no device/USB/flash operations.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
STOCK="${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
REF998="${FM1_BBOY_998:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc}"
REF999="${FM1_BBOY_999:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc}"
for ref in "$STOCK" "$REF998" "$REF999"; do
  if [[ ! -f "$ref" ]]; then
    printf 'STOP: pinned firmware reference missing: %s\n' "$ref" >&2
    exit 2
  fi
done
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
python3 hardware/ac791n/tools/build_beta904_stageaf.py \
  --stock "$STOCK" \
  --reference998 "$REF998" \
  --reference999 "$REF999"
