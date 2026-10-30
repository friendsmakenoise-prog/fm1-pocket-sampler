#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
OUT=hardware/ac791n/build/stageaz_link
mkdir -p "$OUT"
echo '[1/3] Verify pinned FM793 source/image, carried audio, original JLFS geometry and write locks'
python3 tests/stageAZ/test_stageaz.py
echo '[2/3] Compile actual C USB BBX1 engine in native harness (A/B/C transmissions)'
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project tests/stageAZ/test_protocol.c hardware/ac791n/project/stageaz_bbx_receipt_core.c -o "$OUT/stageaz_protocol_host"
"$OUT/stageaz_protocol_host"
echo '[3/4] Actual JieLi link and known-booting-geometry UFW package'
python3 scripts/stageaz_build.py --repo .
python3 scripts/stageaz_package.py --repo .
echo '[4/4] Recovery and full flash backup preflight (no device access)'
python3 scripts/stageaz_preflight.py --repo .
echo 'FM803 CANDIDATE BUILT. AUDIT BEFORE ANY PHYSICAL FLASH.'
