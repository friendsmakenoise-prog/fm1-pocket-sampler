#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${1:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
if [[ ! -f "$STOCK" ]]; then
  echo "STOP: official stock V15 firmware missing at $STOCK"
  exit 1
fi
python3 "$ROOT/hardware/ac791n/tools/build_beta47.py" --stock "$STOCK"
echo
echo 'Candidate built. DO NOT FLASH YET. Upload for review:'
echo "  $ROOT/hardware/ac791n/build/FM1_BBoy_Hardware_Beta47.fwsc"
echo "  $ROOT/hardware/ac791n/build/Beta47_Build_Report.txt"
echo "  $ROOT/hardware/ac791n/build/Beta47_Preflight.txt"
