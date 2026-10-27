#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bash scripts/run-stageS-bbp2-macos.sh
python3 -m unittest discover -s tests -p 'test_beta899_staget.py' -v
OUT="hardware/ac791n/build/stageT"
mkdir -p "$OUT"
clang -std=c11 -O2 -Wall -Wextra -Werror -Wconversion -fno-stack-protector \
  -I hardware/ac791n/project tests/bbt_stageT_bridge_native.c -o "$OUT/bridge_test"
"$OUT/bridge_test"
clang -std=c11 -O1 -g -Wall -Wextra -Werror -Wconversion -fno-stack-protector \
  -fsanitize=address,undefined -fno-omit-frame-pointer \
  -I hardware/ac791n/project tests/bbt_stageT_bridge_native.c -o "$OUT/bridge_asan"
"$OUT/bridge_asan"
