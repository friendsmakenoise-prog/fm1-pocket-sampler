#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/stagebh_adapter_gate.py
python3 scripts/stagebh_combined_compile_gate.py
python3 scripts/stagebh_link.py --link
printf '\nSTAGE BH HAL/USB LINK-ONLY REPORT:\n'
cat hardware/ac791n/build/stagebh_bridge/StageBH_Link_Report.json
