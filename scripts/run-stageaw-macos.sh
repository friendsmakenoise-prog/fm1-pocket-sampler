#!/bin/bash
# Stage AW: bounded foreground CRC, one ABC engine, actual JieLi link; NO DEVICE IO.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
OUT=hardware/ac791n/build/stageaw_link
mkdir -p "$OUT"
echo '[1/4] Incremental CRC real C tests + flash-read fault injection'
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
 tests/stageAW/test_crc_job.c hardware/ac791n/project/stageaw_crc_job.c \
 hardware/ac791n/project/bbau_onecopy_tx.c -o "$OUT/stageaw_crc_host"
"$OUT/stageaw_crc_host"
echo '[2/4] Existing 3-slot transaction and BBX1 regression'
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
 tests/stageAV/test_unified_tx.c hardware/ac791n/project/bbau_onecopy_tx.c -o "$OUT/stageaw_tx_host"
"$OUT/stageaw_tx_host"
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
 tests/stageAV/test_bbav_protocol.c hardware/ac791n/project/bbau_onecopy_tx.c \
 hardware/ac791n/project/bbav_bbx1_abc.c -o "$OUT/stageaw_proto_host"
"$OUT/stageaw_proto_host"
echo '[3/4] Pinned AV source, packaging and read-only Companion progress contract'
python3 tests/stageAW/test_stageaw.py
python3 tests/stageAW/test_status.py
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
 tests/stageAW/test_bridge.c hardware/ac791n/project/stageaw_crc_job.c \
 hardware/ac791n/project/bbau_onecopy_tx.c hardware/ac791n/project/bbav_bbx1_abc.c \
 -o "$OUT/stageaw_bridge_host"
"$OUT/stageaw_bridge_host"
echo '[4/4] Actual JieLi link, guarded review packaging (not installation)'
python3 scripts/stageaw_build.py --repo .
python3 scripts/stageaw_package.py --repo .
echo 'STAGE AW: REVIEW IMAGE ONLY, DO NOT FLASH.'
