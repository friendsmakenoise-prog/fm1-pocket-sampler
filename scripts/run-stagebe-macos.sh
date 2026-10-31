#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
OUT=hardware/ac791n/build/stagebe_link
mkdir -p "$OUT"
printf '[1/3] Pinned-source/feature gate + unchanged FM793 app/VM geometry\n'
python3 tests/stageBE/test_stagebe.py
printf '[2/3] Native compact project journal (save/load, interrupted write, foreign protection)\n'
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
 hardware/ac791n/project/stagebe_project_journal.c tests/stageBE/test_project_journal.c \
 -o "$OUT/stagebe_journal_host"
"$OUT/stagebe_journal_host"
printf '[3/3] Cross-compile AC791N firmware; preserve audio and original FM793 flash geometry\n'
python3 scripts/stagebe_build.py --repo .
python3 scripts/stagebe_package.py --repo .
printf 'REVIEW ONLY: %s\n' "$OUT/FM1_BBoy_StageBE_FM-1_804_SAVE_REVIEW_ONLY.fwsc"
printf 'UPLOAD: %s and %s for an independent binary audit before any flash\n' \
 "$OUT/StageBE_Link_Report.json" "$OUT/StageBE_Package_Report.json"
