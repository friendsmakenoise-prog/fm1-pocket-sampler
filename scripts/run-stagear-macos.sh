#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=hardware/ac791n/build/stagear_link
mkdir -p "$OUT"
[ -f "$HOME/Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip" ] || { echo 'STOP: pinned Beta905 bundle missing';exit 1; }
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
  tests/stageAR/test_stagear_bridge.c \
  hardware/ac791n/project/bba_slot.c hardware/ac791n/project/bba_bbx1.c \
  -o "$OUT/stagear_bridge_test"
"$OUT/stagear_bridge_test"
python3 scripts/stagear_build.py --repo .
python3 scripts/stagear_package.py --repo .
printf '\nSTAGE AR FM-1_796 REVIEW-ONLY BUILD CREATED. DO NOT FLASH.\n'
