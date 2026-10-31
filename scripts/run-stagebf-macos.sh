#!/usr/bin/env bash
# Build LINK-ONLY source proof. Does NOT flash, package FWSC, or send USB.
set -euo pipefail
cd "$(dirname "$0")/.."
CC=$(command -v cc || true)
if [[ -z "$CC" ]]; then echo 'STOP: host C compiler unavailable'; exit 1; fi
mkdir -p hardware/ac791n/build/stagebf_onecopy
"$CC" -std=c11 -O2 -Wall -Wextra -Werror -I hardware/ac791n/project \
 tests/stageBF/test_onecopy.c hardware/ac791n/project/stagebf_onecopy.c \
 -o hardware/ac791n/build/stagebf_onecopy/test_onecopy
hardware/ac791n/build/stagebf_onecopy/test_onecopy
python3 -m unittest discover -s tests/stageBF -p 'test_*.py' -v
python3 scripts/stagebf_onecopy.py --link
printf '\nLINK-ONLY RESULT (DO NOT FLASH):\n'
cat hardware/ac791n/build/stagebf_onecopy/StageBF_Link_Report.json
