#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p hardware/ac791n/build/stagebd
printf '\n[1/3] Validate Stage BD project ownership and existing FM803 feature contract\n'
python3 scripts/stagebd_feature_gate.py
printf '\n[2/3] Native host project journal regression and interrupted-write recovery\n'
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
 hardware/ac791n/project/bbbd_project_journal.c tests/stageBD/test_project_journal.c \
 -o hardware/ac791n/build/stagebd/stagebd_journal_test
hardware/ac791n/build/stagebd/stagebd_journal_test
printf '\n[3/3] Read-only inventory of existing full-flash backup pair\n'
python3 scripts/stagebd_project_region_scan.py
printf '\nSTAGE BD: OFFLINE SCAN ONLY, NO DEVICE FLASH, NO DEVICE WRITES\n'
