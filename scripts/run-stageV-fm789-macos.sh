#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
mkdir -p hardware/ac791n/build
CC="${CC:-clang}"
"$CC" -std=c11 -Wall -Wextra -Werror -O2 -fno-stack-protector -Ihardware/ac791n/project \
  tests/bbu_stagev_hw_mock.c -o hardware/ac791n/build/stageV_nor_mock
hardware/ac791n/build/stageV_nor_mock
"$CC" -std=c11 -Wall -Wextra -Werror -O1 -g -fno-stack-protector \
 -fsanitize=address,undefined -fno-omit-frame-pointer -Ihardware/ac791n/project \
 tests/bbu_stagev_hw_mock.c -o hardware/ac791n/build/stageV_nor_mock_asan
hardware/ac791n/build/stageV_nor_mock_asan
"$CC" -std=c11 -Wall -Wextra -Werror -O2 -fno-stack-protector -Ihardware/ac791n/project \
 hardware/ac791n/project/bbu_sector_journal.c tests/bbu_sector_host.c -o hardware/ac791n/build/stageV_journal_test
hardware/ac791n/build/stageV_journal_test
"$CC" -std=c11 -Wall -Wextra -Werror -O1 -g -fno-stack-protector -fsanitize=address,undefined \
 -fno-omit-frame-pointer -Ihardware/ac791n/project hardware/ac791n/project/bbu_sector_journal.c \
 tests/bbu_sector_host.c -o hardware/ac791n/build/stageV_journal_asan
hardware/ac791n/build/stageV_journal_asan
python3 -m py_compile hardware/ac791n/tools/beta901_stagev_controls.py hardware/ac791n/tools/build_beta901_stagev.py
python3 scripts/audit-stageV-sector-reservation.py
