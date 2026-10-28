#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cc -DBBX_STAGEAB_HOST_TEST=1 -std=c11 -O2 -Wall -Wextra -Werror -pedantic -Ihardware/ac791n/project \
 hardware/ac791n/project/bbx_sample_a_shadow.c tests/stageAB/test_sample_a_shadow.c -o "$tmp/stageAB"
"$tmp/stageAB"
cc -DBBX_STAGEAB_HOST_TEST=1 -std=c11 -O2 -Wall -Wextra -Werror -pedantic -Ihardware/ac791n/project \
 hardware/ac791n/project/bbx_sample_a_shadow.c tests/stageAE/test_foreign_guard.c -o "$tmp/stageAE"
"$tmp/stageAE"
if cc -DBBX_STAGEAB_HOST_TEST=0 -std=c11 -c -Ihardware/ac791n/project hardware/ac791n/project/bbx_sample_a_shadow.c -o "$tmp/should_fail.o" >"$tmp/guard.log" 2>&1; then
 echo 'STOP: hardware compile lock was bypassed' >&2;exit 1
fi
python3 scripts/audit-stageAE-app-headroom.py
printf '\nPASS: Stage AE is HOST ONLY: no device flash, sample transfer or firmware rebuild.\n'
