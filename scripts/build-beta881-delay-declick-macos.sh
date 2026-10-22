#!/usr/bin/env bash
# Builds a candidate only. All original JieLi, boot, app, RAM and bank gates survive.
set -euo pipefail
cd "$(dirname "$0")/.."
STOCK="${FM1_STOCK_V15:-$PWD/hardware/ac791n/reference/FM-1.fwsc}"
REF998="${FM1_BBOY_998:-$PWD/hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc}"
REF999="${FM1_BBOY_999:-$PWD/hardware/ac791n/build/FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc}"
for file in "$STOCK" "$REF998" "$REF999"; do
    if [[ ! -f "$file" ]]; then
        printf 'STOP: missing pinned reference firmware: %s\n' "$file" >&2
        exit 2
    fi
done
python3 ./hardware/ac791n/tools/build_beta881_delay_declick.py \
    --stock "$STOCK" --reference998 "$REF998" --reference999 "$REF999"
