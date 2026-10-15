#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 -m unittest discover -s tests -p 'test_beta71_stageE.py' -v
python3 hardware/ac791n/tools/beta71_stage_e_storage_gate.py
printf '\nSTAGE E: OFFLINE JOURNAL / MAP ONLY. NO FWSC CREATED, NO FLASH WRITES.\n'
printf 'UPLOAD: hardware/ac791n/build/Beta71_StageE_Persistence_Gate_Report.txt\n'
