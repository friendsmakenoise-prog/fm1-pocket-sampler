#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
STOCK="${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
REF="${FM1_BBOY_998:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc}"
[[ -f "$STOCK" ]] || { echo "STOP: original pinned V15 stock firmware missing: $STOCK" >&2; exit 1; }
[[ -f "$REF" ]] || { echo "STOP: exact Stage C hardware-confirmed FM-1_998 firmware missing: $REF" >&2; exit 1; }
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
python3 hardware/ac791n/tools/build_beta71_stage_d.py --stock "$STOCK" --reference "$REF"
