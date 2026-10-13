#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${1:-${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}}"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
[[ -f "$STOCK" ]] || { echo 'STOP: pinned official V15 firmware missing' >&2; exit 1; }
# Never allow an old Beta697 output to masquerade as a successful Fix1 build.
rm -f "$ROOT/hardware/ac791n/build/FM1_BBoy_Hardware_Beta697.fwsc" \
      "$ROOT/hardware/ac791n/build/Beta697_Build_Report.txt" \
      "$ROOT/hardware/ac791n/build/Beta697_Preflight.txt"
python3 "$ROOT/hardware/ac791n/tools/build_beta697.py" --stock "$STOCK"
echo 'CANDIDATE ONLY — upload Beta697 firmware, report, preflight. DO NOT FLASH.'
