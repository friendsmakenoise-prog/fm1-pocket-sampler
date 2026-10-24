#!/usr/bin/env bash
# Review-only build. No FM-1 USB / flash commands.
set -euo pipefail
cd "$(dirname "$0")/.."
STOCK="${FM1_STOCK_V15:-$PWD/hardware/ac791n/reference/FM-1.fwsc}"
REF998="${FM1_BBOY_998:-$PWD/hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc}"
REF999="${FM1_BBOY_999:-$PWD/hardware/ac791n/build/FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc}"
for file in "$STOCK" "$REF998" "$REF999"; do
    [[ -f "$file" ]] || { echo "STOP: missing pinned reference firmware: $file" >&2; exit 2; }
done
python3 ./hardware/ac791n/tools/build_beta89_fx_recall.py \
    --stock "$STOCK" --reference998 "$REF998" --reference999 "$REF999"
