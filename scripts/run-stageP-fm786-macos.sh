#!/usr/bin/env bash
# Host source/journal checks, NO USB or hardware.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -p 'test_beta898_stagep.py' -v
if command -v clang >/dev/null 2>&1; then
  mkdir -p hardware/ac791n/build
  clang -std=c11 -Os -Wall -Wextra -Werror -ffreestanding \
    -Ihardware/ac791n/project \
    tests/bbn_journal_native.c hardware/ac791n/project/bbn_journal.c \
    -o hardware/ac791n/build/bbn_stagep_host
  hardware/ac791n/build/bbn_stagep_host
else
  printf 'STOP: clang unavailable; host journal tests not run\n' >&2; exit 2
fi
