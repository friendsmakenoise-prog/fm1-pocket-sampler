#!/bin/bash
# Stage AV: actual JiELi link + unified ABC BBX1, always DO NOT FLASH.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
OUT=hardware/ac791n/build/stageav_link
mkdir -p "$OUT"
echo '[1/4] Unified ABC flash transaction: real C, simulated NOR only'
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
 tests/stageAV/test_unified_tx.c hardware/ac791n/project/bbau_onecopy_tx.c \
 -o "$OUT/stageav_unified_tx_host"
"$OUT/stageav_unified_tx_host"
echo '[2/4] Unified BBX1: 3-slot packet protocol, existing wire format, simulated NOR only'
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
 tests/stageAV/test_bbav_protocol.c hardware/ac791n/project/bbau_onecopy_tx.c \
 hardware/ac791n/project/bbav_bbx1_abc.c \
 -o "$OUT/stageav_bbx1_host"
"$OUT/stageav_bbx1_host"
echo '[3/4] Authenticated AU source transform and firmware repackage regression'
python3 tests/stageAV/test_stageav.py
printf '[4/4] JieLi link of ONE ABC engine and candidate one-copy firmware packaging\n'
python3 scripts/stageav_build.py --repo .
python3 scripts/stageav_package.py --repo .
echo 'STAGE AV: HOST AND JIELI LINK PASS — DO NOT FLASH FM-1_799.'
