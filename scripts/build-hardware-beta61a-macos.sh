#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${1:-${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}}"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
if [[ ! -f "$STOCK" ]]; then echo 'STOP: pinned official V15 stock firmware missing' >&2; exit 1; fi
python3 "$ROOT/hardware/ac791n/tools/build_beta61a.py" --stock "$STOCK"
echo 'CANDIDATE ONLY — independent firmware audit required before flashing.'
for f in FM1_BBoy_Hardware_Beta61A.fwsc Beta61A_Build_Report.txt Beta61A_Preflight.txt; do
    echo "  $ROOT/hardware/ac791n/build/$f"
done
