#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${1:-${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}}"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
[[ -f "$STOCK" ]] || { echo 'STOP: pinned official V15 reference firmware missing' >&2; exit 1; }
python3 "$ROOT/hardware/ac791n/tools/build_beta61b.py" --stock "$STOCK"
echo 'CANDIDATE ONLY. Audit firmware + build + preflight reports before flashing.'
for f in FM1_BBoy_Hardware_Beta61B.fwsc Beta61B_Build_Report.txt Beta61B_Preflight.txt; do
  echo "$ROOT/hardware/ac791n/build/$f"
done
