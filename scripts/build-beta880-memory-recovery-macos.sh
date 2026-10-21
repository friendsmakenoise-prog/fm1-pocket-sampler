#!/usr/bin/env bash
# Beta 8.8 launcher fix: forward the *same* required stock/998/999 images
# as scripts/report-beta878-resources.py, without relaxing any guard.
set -euo pipefail
cd "$(dirname "$0")/.."

STOCK="${FM1_STOCK_V15:-$PWD/hardware/ac791n/reference/FM-1.fwsc}"
REF998="${FM1_BBOY_998:-$PWD/hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc}"
REF999="${FM1_BBOY_999:-$PWD/hardware/ac791n/build/FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc}"

for reference in "$STOCK" "$REF998" "$REF999"; do
    if [[ ! -f "$reference" ]]; then
        printf 'STOP: required pinned firmware reference missing: %s\n' "$reference" >&2
        exit 2
    fi
done

python3 ./hardware/ac791n/tools/build_beta880_memory_recovery.py \
    --stock "$STOCK" \
    --reference998 "$REF998" \
    --reference999 "$REF999"
