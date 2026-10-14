#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 -m unittest discover -s tests -p 'test_beta71_*.py' -v
python3 hardware/ac791n/tools/beta71_state_inventory.py
printf '\nBETA 7.1 STAGE A: SAVE FORMAT / INVENTORY PASS (RAM/OFFLINE ONLY)\n'
printf 'NO HARDWARE FIRMWARE WAS BUILT; NO FLASH WRITES WERE AUTHORIZED.\n'
printf 'Report: hardware/ac791n/build/Beta71_State_Inventory.txt\n'
