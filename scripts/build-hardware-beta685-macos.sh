#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${1:-${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}}"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
[[ -f "$STOCK" ]] || { echo 'STOP: pinned FM-1 V15 stock image missing' >&2; exit 1; }
python3 "$ROOT/hardware/ac791n/tools/build_beta685.py" --stock "$STOCK"
echo 'CANDIDATE ONLY - upload these three files BEFORE flashing:'
for file in FM1_BBoy_Hardware_Beta685.fwsc Beta685_Build_Report.txt Beta685_Preflight.txt; do
 echo "$ROOT/hardware/ac791n/build/$file"
done
