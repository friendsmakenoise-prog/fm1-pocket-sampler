#!/usr/bin/env bash
# Offline-only: no hardware IO or MIDI.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -p 'test_companion_lean50_fm785.py' -v
CC="${CC:-clang}"
"$CC" -std=c11 -O2 -Wall -Wextra -Werror -Wconversion \
  -Ihardware/ac791n/project \
  tests/bbn_journal_native.c hardware/ac791n/project/bbn_journal.c \
  -o /tmp/bboy_phaseO_journal_test
/tmp/bboy_phaseO_journal_test
