#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 hardware/ac791n/tools/beta696_storage_ownership.py
printf 'Offline analysis complete. Do NOT flash firmware for this step.\n'
