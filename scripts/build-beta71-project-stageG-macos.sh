#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
STOCK="${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
REF998="${FM1_BBOY_998:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc}"
REF999="${FM1_BBOY_999:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc}"
[[ -f "$STOCK" ]] || { echo 'STOP: pinned official V15 stock firmware missing' >&2; exit 1; }
[[ -f "$REF998" ]] || { echo 'STOP: hardware-tested FM-1_998 reference missing' >&2; exit 1; }
[[ -f "$REF999" ]] || { echo 'STOP: hardware-tested FM-1_999 reference missing' >&2; exit 1; }
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
python3 hardware/ac791n/tools/build_beta71_stage_g.py --stock "$STOCK" --reference998 "$REF998" --reference999 "$REF999"
