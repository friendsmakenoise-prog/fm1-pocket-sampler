#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
# Full Stage V journal/adapter simulations and original source compiler gates.
bash ./scripts/run-stageV-fm789-macos.sh
CC="${CC:-clang}"
"$CC" -std=c11 -Wall -Wextra -Werror -Wno-unused-function -Wno-unused-variable -O2 -fno-stack-protector \
 tests/bbw_stagew_flash_load_mock.c -o hardware/ac791n/build/stageW_load_mock
hardware/ac791n/build/stageW_load_mock
"$CC" -std=c11 -Wall -Wextra -Werror -Wno-unused-function -Wno-unused-variable -O1 -g -fno-stack-protector \
 -fsanitize=address,undefined -fno-omit-frame-pointer \
 tests/bbw_stagew_flash_load_mock.c -o hardware/ac791n/build/stageW_load_mock_asan
hardware/ac791n/build/stageW_load_mock_asan
python3 -m unittest discover -s tests -p 'test_beta902_stagew.py' -v
python3 -m unittest discover -s tests -p 'test_companion_fm790_source.py' -v
python3 -m py_compile hardware/ac791n/tools/build_beta902_stagew.py
