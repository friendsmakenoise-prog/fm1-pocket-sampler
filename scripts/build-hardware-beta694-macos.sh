#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${1:-${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}}"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
[[ -f "$STOCK" ]] || { echo 'STOP: pinned V15 stock firmware missing' >&2; exit 1; }
python3 "$ROOT/hardware/ac791n/tools/build_beta694.py" --stock "$STOCK"
echo 'UPLOAD Beta694 candidate, build report, preflight for independent binary audit. DO NOT FLASH.'
