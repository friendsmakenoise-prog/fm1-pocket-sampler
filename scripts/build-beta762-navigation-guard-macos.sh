#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
STOCK="${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
REF998="${FM1_BBOY_998:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc}"
REF999="${FM1_BBOY_999:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc}"
for p in "$STOCK" "$REF998" "$REF999"; do
  [[ -f "$p" ]] || { echo "STOP: missing pinned firmware reference $p" >&2; exit 1; }
done
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
python3 hardware/ac791n/tools/build_beta762_navigation_guard.py --stock "$STOCK" --reference998 "$REF998" --reference999 "$REF999"
