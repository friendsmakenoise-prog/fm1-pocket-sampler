#!/usr/bin/env bash
# FM-1_789 EXPERIMENTAL WRITE-CAPABLE REVIEW BUNDLE, NOT FLASH APPROVED.
# Requires installed Stage U source, exact original references and both verified flash backups.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
STOCK="${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
REF998="${FM1_BBOY_998:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc}"
REF999="${FM1_BBOY_999:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc}"
for ref in "$STOCK" "$REF998" "$REF999"; do
 [[ -f "$ref" ]] || { echo "STOP: pinned firmware reference missing: $ref" >&2; exit 2; }
done
python3 scripts/audit-stageV-sector-reservation.py
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
python3 hardware/ac791n/tools/build_beta901_stagev.py --stock "$STOCK" \
 --reference998 "$REF998" --reference999 "$REF999"
