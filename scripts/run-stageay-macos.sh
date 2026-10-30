#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
OUT=hardware/ac791n/build/stageay_link
mkdir -p "$OUT"

echo '[1/5] Authenticate FM-1_793 and FM-1_801; test source locks, geometry and FWSC mutation controls'
python3 tests/stageAY/test_stageay.py

echo '[2/5] Confirm inherited flash protocol / transaction regression (no device access)'
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project tests/stageAV/test_unified_tx.c hardware/ac791n/project/bbau_onecopy_tx.c -o "$OUT/stageay_tx_host"
"$OUT/stageay_tx_host"
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project tests/stageAV/test_bbav_protocol.c hardware/ac791n/project/bbau_onecopy_tx.c hardware/ac791n/project/bbav_bbx1_abc.c -o "$OUT/stageay_bbx_host"
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project tests/stageAY/test_bridge.c hardware/ac791n/project/stageaw_crc_job.c hardware/ac791n/project/bbau_onecopy_tx.c hardware/ac791n/project/bbav_bbx1_abc.c -o "$OUT/stageay_bridge_host"
"$OUT/stageay_bridge_host"
"$OUT/stageay_bbx_host"
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project tests/stageAY/test_bridge.c hardware/ac791n/project/stageaw_crc_job.c hardware/ac791n/project/bbau_onecopy_tx.c hardware/ac791n/project/bbav_bbx1_abc.c -o "$OUT/stageay_bridge_host"
"$OUT/stageay_bridge_host"

echo '[3/5] Cross-link FM-1_802 boot-isolation application using actual JieLi toolchain'
python3 scripts/stageay_build.py --repo .

echo '[4/5] Produce FM-1_802 DIAGNOSTIC candidate with EXACT FM-1_801 JLFS geometry'
python3 scripts/stageay_package.py --repo .

echo '[5/5] Fail-closed physical-sector, legacy-config and power-loss CRC decision'
python3 scripts/stageay_constraints.py --repo .
echo 'STAGE AY COMPLETE. FM-1_802 is diagnostic-only and NOT approved for flashing.'
