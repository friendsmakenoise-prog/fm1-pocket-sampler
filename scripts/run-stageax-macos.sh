#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
OUT=hardware/ac791n/build/stageax_link
mkdir -p "$OUT"
echo '[1/4] Stage AX boot quarantine and fixed-layout regression checks'
python3 tests/stageAX/test_stageax.py
echo '[2/4] Unified ABC storage, BBX1 and bounded CRC host regression'
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project tests/stageAV/test_unified_tx.c hardware/ac791n/project/bbau_onecopy_tx.c -o "$OUT/stageax_tx_host"
"$OUT/stageax_tx_host"
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project tests/stageAV/test_bbav_protocol.c hardware/ac791n/project/bbau_onecopy_tx.c hardware/ac791n/project/bbav_bbx1_abc.c -o "$OUT/stageax_proto_host"
"$OUT/stageax_proto_host"
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project tests/stageAW/test_crc_job.c hardware/ac791n/project/stageaw_crc_job.c hardware/ac791n/project/bbau_onecopy_tx.c -o "$OUT/stageax_crc_host"
"$OUT/stageax_crc_host"
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project tests/stageAX/test_bridge.c hardware/ac791n/project/stageaw_crc_job.c hardware/ac791n/project/bbau_onecopy_tx.c hardware/ac791n/project/bbav_bbx1_abc.c -o "$OUT/stageax_bridge_host"
"$OUT/stageax_bridge_host"
echo '[3/4] Genuine JieLi cross-link with startup quarantine'
python3 scripts/stageax_build.py --repo .
echo '[4/4] Generate review-only package, compare known-good JLFS geometry'
python3 scripts/stageax_package.py --repo .
python3 scripts/stageax_boot_layout.py --repo .
echo 'STAGE AX COMPLETE: DO NOT FLASH FM-1_801.'
