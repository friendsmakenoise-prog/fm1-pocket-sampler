#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${1:-${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}}"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
if [[ ! -f "$STOCK" ]]; then echo 'STOP: official V15 firmware reference missing' >&2; exit 1; fi
python3 "$ROOT/hardware/ac791n/tools/build_beta531.py" --stock "$STOCK"
echo 'CANDIDATE ONLY: no flash until independently audited.'
for f in FM1_BBoy_Hardware_Beta531.fwsc Beta531_Build_Report.txt Beta531_Preflight.txt; do
  echo "  $ROOT/hardware/ac791n/build/$f"
done
