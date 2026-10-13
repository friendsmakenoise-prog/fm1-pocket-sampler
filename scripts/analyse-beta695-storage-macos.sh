#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
BETA694="$ROOT/hardware/ac791n/build/FM1_BBoy_Hardware_Beta694.fwsc"
[[ -f "$STOCK" ]] || { echo 'STOP: official pinned FM-1 V15 stock FWSC missing' >&2; exit 1; }
[[ -f "$BETA694" ]] || { echo 'STOP: audited Beta694 FWSC missing in hardware/ac791n/build/' >&2; exit 1; }
python3 "$ROOT/hardware/ac791n/tools/beta695_storage_forensics.py" --stock "$STOCK" --beta694 "$BETA694" --out "$ROOT/hardware/ac791n/build"
echo 'BETA695 STORAGE INVESTIGATION ONLY — no firmware created, DO NOT FLASH.'
