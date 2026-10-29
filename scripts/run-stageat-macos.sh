#!/bin/bash
# Stage AT FM-1_797: local code + target compiler only; NEVER connects to the FM-1.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
OUT=hardware/ac791n/build/stageat_link
mkdir -p "$OUT"
if [ ! -f "$HOME/Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip" ]; then
 echo 'STOP STAGE AT: authenticated Beta905/FM-1_793 bundle absent in ~/Downloads';exit 1
fi
if [ ! -f hardware/ac791n/build/stagear_link/StageAR_Link_Report.json ] || \
   [ ! -f hardware/ac791n/build/stagear_link/FM1_BBoy_StageAR_FM-1_796_REVIEW_ONLY.fwsc ]; then
 echo 'STOP STAGE AT: Stage AR JieLi link + FM-1_796 parent firmware are required; DO NOT FLASH.';exit 1
fi
(
 echo '[1/5] Existing Stage AS sound-vault tests'
 python3 tests/stageAS/test_swap_staging.py
 echo '[2/5] Stage AT native firmware bridge validation'
 cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
  tests/stageAT/test_stageat_bridge.c \
  hardware/ac791n/project/bba_slot.c hardware/ac791n/project/bba_bbx1.c \
  -o "$OUT/stageat_host_bridge_test"
 "$OUT/stageat_host_bridge_test"
 echo '[3/5] Stage AT verified backup / 50-preset tests'
 python3 tests/stageAT/test_swap_manager.py
 echo '[4/5] Stage AT read-only BBX1 capability protocol tests'
 python3 tests/stageAT/test_capability_status.py
 echo 'HOST-INTEGRATION: PASS; NO USB/MIDI/DEVICE ACCESS'
) | tee "$OUT/StageAT_Host_Test_Log.txt"
echo '[5/5] REAL JieLi link and verified FM-1_797 package — REVIEW ONLY'
python3 scripts/stageat_build.py --repo .
python3 scripts/stageat_package.py --repo .
echo 'SUCCESS: FM-1_797 DEVELOPMENT REVIEW PACKAGE. DO NOT FLASH / DO NOT ACTIVATE.'
