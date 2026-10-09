#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${1:-${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}}"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
if [[ ! -f "$STOCK" ]]; then echo 'STOP: official V15 firmware reference not found' >&2; exit 1; fi
python3 "$ROOT/hardware/ac791n/tools/build_beta53.py" --stock "$STOCK"
echo
echo 'CANDIDATE ONLY: do not flash until independent audit.'
for f in FM1_BBoy_Hardware_Beta53.fwsc Beta53_Build_Report.txt Beta53_Preflight.txt; do
    echo "  $ROOT/hardware/ac791n/build/$f"
done
