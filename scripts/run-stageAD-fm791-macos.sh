#!/usr/bin/env bash
# Safe host tests only. Never connects to or modifies physical FM-1.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 scripts/check-fm791-candidate.py
python3 tests/stageAD/test_live_receipt.py
python3 tests/stageAD/test_installer.py
python3 -m py_compile companion/bboy_live_rehearsal.py companion/bboy_crate.py companion/bboy_devicelink.py
python3 scripts/install-companion-crate-receipt-v1437.py --check
