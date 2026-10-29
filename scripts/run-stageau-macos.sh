#!/bin/bash
# Stage AU: verified one-copy A/B/C candidate. HOST/COMPILER ONLY, NO DEVICE ACCESS.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
OUT=hardware/ac791n/build/stageau_link
mkdir -p "$OUT"
echo '[1/4] Authenticated FM793 source, three-slot image and packaging regression'
python3 tests/stageAU/test_stageau.py | tee "$OUT/StageAU_Host_Test_Log.txt"
echo '[2/4] Native C three-slot overwrite transaction + existing Companion tests'
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
  tests/stageAU/test_onecopy_tx.c hardware/ac791n/project/bbau_onecopy_tx.c \
  hardware/ac791n/project/bba_slot.c -o "$OUT/stageau_onecopy_tx_host"
"$OUT/stageau_onecopy_tx_host"
python3 tests/stageAS/test_swap_staging.py | tail -n 2
python3 tests/stageAT/test_swap_manager.py | tail -n 2
python3 tests/stageAT/test_capability_status.py | tail -n 2
echo '[3/4] Actual JieLi link (will STOP safely on budget/anchor failure)'
python3 scripts/stageau_build.py --repo .
echo '[4/4] Authenticated one-copy A/B/C firmware packaging — REVIEW ONLY'
python3 scripts/stageau_package.py --repo .
echo 'SUCCESS: FM-1_798 ONE-COPY DEVELOPMENT PACKAGE. ABSOLUTELY DO NOT FLASH.'
