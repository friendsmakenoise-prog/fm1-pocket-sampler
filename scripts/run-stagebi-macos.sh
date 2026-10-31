#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
printf '[1/4] Exact FM804 feature and NOR bounds source gates\n'
python3 tests/stageBI/test_stagebi.py
python3 scripts/stagebi_combined_compile_gate.py
printf '[2/4] Existing one-copy / BBX2 non-hardware regression\n'
python3 -m unittest discover -s tests/stageBG -p 'test_python_wire.py' -v
printf '[3/4] Cross link temporary factory-playback provisioner on Mac\n'
python3 scripts/stagebi_build.py
printf '[4/4] Package known-boot-layout review-only JLFS image\n'
python3 scripts/stagebi_package.py
printf 'DO NOT FLASH before independent binary review. Upload StageBI_Link_Report.json, StageBI_Package_Report.json, and review .fwsc\n'
