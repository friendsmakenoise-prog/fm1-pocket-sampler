#!/usr/bin/env bash
# Stage T / FM-1_787 review build. Reuse EXACT pinned reference paths
# supported by the previously successful FM-1_785 Lean50 launcher.
# No USB/device operations, firmware installation, or flash writes.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
STOCK="${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
REF998="${FM1_BBOY_998:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc}"
REF999="${FM1_BBOY_999:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc}"
for ref in "$STOCK" "$REF998" "$REF999"; do
  if [[ ! -f "$ref" ]]; then
    printf 'STOP: pinned firmware reference missing: %s\n' "$ref" >&2
    printf 'If the earlier FM-1_785 build used alternate references, export FM1_STOCK_V15, FM1_BBOY_998, and FM1_BBOY_999 before retrying.\n' >&2
    exit 2
  fi
done
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
python3 hardware/ac791n/tools/build_beta899_staget.py \
  --stock "$STOCK" \
  --reference998 "$REF998" \
  --reference999 "$REF999"
