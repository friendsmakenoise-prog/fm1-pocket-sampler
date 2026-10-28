#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)";cd "$ROOT"
mkdir -p hardware/ac791n/build
CC="${CC:-clang}"
"$CC" -std=c11 -Wall -Wextra -Werror -O2 -fno-stack-protector -Ihardware/ac791n/project \
  hardware/ac791n/project/bbu_sector_journal.c tests/bbu_sector_host.c \
  -o hardware/ac791n/build/stageU_sector_test
hardware/ac791n/build/stageU_sector_test
"$CC" -std=c11 -Wall -Wextra -Werror -O1 -g -fno-stack-protector \
 -fsanitize=address,undefined -fno-omit-frame-pointer -Ihardware/ac791n/project \
 hardware/ac791n/project/bbu_sector_journal.c tests/bbu_sector_host.c \
 -o hardware/ac791n/build/stageU_sector_test_asan
hardware/ac791n/build/stageU_sector_test_asan

"$CC" -std=c11 -Wall -Wextra -Werror -O2 -fno-stack-protector -Ihardware/ac791n/project \
  tests/bbu_adapter_guard_host.c -o hardware/ac791n/build/stageU_adapter_guard_test
hardware/ac791n/build/stageU_adapter_guard_test
