#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SAMPLES="${1:-$HOME/Documents/FM1 B-Boy/Prepared Samples}"
if [[ ! -f "$SAMPLES/ABC_3track_14400_ulaw.bank" ]]; then
    echo "STOP: Companion's FIXED A/B/C prepared sample bank not found in: $SAMPLES" >&2
    echo 'Open Companion v0.11 -> A/B/C Sampler, Prepare selected slot A/B/C, Build A/B/C bank.' >&2
    echo 'If you selected another output folder, pass its exact path as the first argument.' >&2
    exit 2
fi
python3 "$ROOT/hardware/ac791n/tools/beta702_customrom.py" \
    --samples "$SAMPLES" \
    --baseline "$ROOT/hardware/ac791n/build/FM1_BBoy_Hardware_Beta699.fwsc" \
    --outdir "$ROOT/hardware/ac791n/build"
