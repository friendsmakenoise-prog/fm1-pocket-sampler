#!/usr/bin/env bash
# Safe diagnostic of Stage AH Beta905 historic-bank relocation STOP.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 hardware/ac791n/tools/stageah_relocation_audit.py
