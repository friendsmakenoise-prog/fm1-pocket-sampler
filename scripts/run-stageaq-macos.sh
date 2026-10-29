#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=hardware/ac791n/build/stageaq_link
mkdir -p "$OUT"
[ -f "$HOME/Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip" ] || {
  echo 'STOP: authenticated Beta905 ZIP missing from Downloads';exit 1;
}
# One focused native C integration/ABI test; no hardware access.
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
  tests/stageAQ/test_stageaq_bridge.c \
  hardware/ac791n/project/bba_slot.c hardware/ac791n/project/bba_bbx1.c \
  -o "$OUT/stageaq_bridge_test"
"$OUT/stageaq_bridge_test"
# Actual AC791N toolchain build, then review-only package and verification.
python3 scripts/stageaq_build.py --repo .
python3 scripts/stageaq_package.py --repo .
printf '\nSTAGE AQ REVIEW PACKAGE CREATED. DO NOT FLASH OR PERFORM NOR WRITES.\n'
