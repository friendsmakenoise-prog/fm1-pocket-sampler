#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${1:-${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}}"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
[[ -f "$STOCK" ]] || { echo 'STOP: official pinned V15 stock firmware missing' >&2; exit 1; }
python3 "$ROOT/hardware/ac791n/tools/build_beta63.py" --stock "$STOCK"
echo 'CANDIDATE ONLY. Upload firmware + build + preflight reports for independent audit.'
for f in FM1_BBoy_Hardware_Beta63.fwsc Beta63_Build_Report.txt Beta63_Preflight.txt; do
  echo "$ROOT/hardware/ac791n/build/$f"
done
