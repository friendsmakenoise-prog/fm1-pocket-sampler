#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)";cd "$ROOT"
python3 ./scripts/check-stageU-writegate-fm788.py
bash ./scripts/run-stageU-sector-host-macos.sh
python3 ./scripts/audit-stageU-sector-reservation.py
