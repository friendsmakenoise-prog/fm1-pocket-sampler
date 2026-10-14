#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
STOCK="${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
REF="${FM1_BBOY_997:-$HOME/Documents/FM1 B-Boy/Firmware Updates/FM1_BBoy_CustomROM_FM-1_997_ABC.fwsc}"
[[ -f "$STOCK" ]] || { echo "STOP: missing pinned original V15 stock image $STOCK" >&2; exit 1; }
[[ -f "$REF" ]] || { echo "STOP: missing exact installed FM-1_997 FWSC $REF" >&2; exit 1; }
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
python3 hardware/ac791n/tools/build_beta71_ram_candidate.py --stock "$STOCK" --reference "$REF"
