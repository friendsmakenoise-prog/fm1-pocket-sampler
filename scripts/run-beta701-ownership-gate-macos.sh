#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STOCK="${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
python3 "$ROOT/hardware/ac791n/tools/beta701_ownership_gate.py" --stock "$STOCK"
