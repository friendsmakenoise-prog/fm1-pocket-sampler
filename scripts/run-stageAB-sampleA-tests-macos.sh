#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
cc -DBBX_STAGEAB_HOST_TEST=1 -std=c11 -O2 -Wall -Wextra -Werror -pedantic -Ihardware/ac791n/project \
 hardware/ac791n/project/bbx_sample_a_shadow.c tests/stageAB/test_sample_a_shadow.c -o "$TMP/stageAB"
"$TMP/stageAB"
python3 scripts/audit-stageAB-sampleA-window.py --self-test
python3 scripts/audit-stageAB-sampleA-window.py
python3 -m unittest discover -s tests/stageAB -p 'test_*.py' -v
printf '\nPASS Stage AB: all SAMPLE A host checks; no device commands or flash writes.\n'
