#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${1:-${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}}"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
if [[ ! -f "$STOCK" ]]; then echo 'STOP: official stock V15 firmware missing' >&2; exit 1; fi
python3 "$ROOT/hardware/ac791n/tools/build_beta51.py" --stock "$STOCK"
echo
echo 'Candidate only. DO NOT FLASH before independent firmware/preflight validation.'
echo "  $ROOT/hardware/ac791n/build/FM1_BBoy_Hardware_Beta51.fwsc"
echo "  $ROOT/hardware/ac791n/build/Beta51_Build_Report.txt"
echo "  $ROOT/hardware/ac791n/build/Beta51_Preflight.txt"
