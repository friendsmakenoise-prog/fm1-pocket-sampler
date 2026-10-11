#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${1:-${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}}"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
[[ -f "$STOCK" ]] || { echo 'STOP: pinned official V15 base missing' >&2; exit 1; }
python3 "$ROOT/hardware/ac791n/tools/build_beta67.py" --stock "$STOCK"
echo 'CANDIDATE ONLY: upload FWSC, build report and preflight for independent audit BEFORE flash.'
for f in FM1_BBoy_Hardware_Beta67.fwsc Beta67_Build_Report.txt Beta67_Preflight.txt; do
    echo "$ROOT/hardware/ac791n/build/$f"
done
