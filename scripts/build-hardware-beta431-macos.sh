#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${1:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"

if [[ ! -f "$STOCK" ]]; then
  echo "Official stock V15 firmware not found:"
  echo "  $STOCK"
  echo
  echo "Copy the M-VAVE FM-1.fwsc into hardware/ac791n/reference/"
  echo "or pass its path as the first argument."
  exit 1
fi

python3 "$ROOT/hardware/ac791n/tools/build_beta431.py" --stock "$STOCK"

echo
echo "Build complete. DO NOT FLASH YET."
echo "Please upload these three files for review:"
echo "  $ROOT/hardware/ac791n/build/FM1_BBoy_Hardware_Beta431.fwsc"
echo "  $ROOT/hardware/ac791n/build/Beta431_Build_Report.txt"
echo "  $ROOT/hardware/ac791n/build/Beta431_Preflight.txt"
