#!/usr/bin/env bash
# Build and exercise Stage N journal using host C compiler ONLY.
# No FM-1 interaction, no firmware install, no writes outside temp directory.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p hardware/ac791n/build
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
CC="${CC:-clang}"
"$CC" -std=c11 -O2 -Wall -Wextra -Werror -Wconversion \
 -Ihardware/ac791n/project \
 hardware/ac791n/project/bbn_journal.c tests/bbn_journal_native.c \
 -o "$TMP/stageN-journal"
"$TMP/stageN-journal" | tee hardware/ac791n/build/StageN_Journal_Host_Test_Report.txt
printf '\nNo hardware service, flash writer, firmware build or installation was invoked.\n'
printf 'NEXT FIRMWARE ID RESERVED: FM-1_785 (not yet built).\n'
