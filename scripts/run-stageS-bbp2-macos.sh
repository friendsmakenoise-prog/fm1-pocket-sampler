#!/usr/bin/env bash
# Firmware-layout BBP2 scratch restore tests; NO device I/O.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="hardware/ac791n/build/stageS"
mkdir -p "$OUT"
CC="${CC:-clang}"
SRC="hardware/ac791n/project/bbp2_compact.c"
CFLAGS=(-std=c11 -Os -Wall -Wextra -Werror -Wconversion -ffreestanding -fno-builtin -fno-stack-protector)
"$CC" "${CFLAGS[@]}" -I hardware/ac791n/project -c "$SRC" -o "$OUT/bbp2_freestanding.o"
if nm -u "$OUT/bbp2_freestanding.o" | grep -v '^$' > "$OUT/undefined.txt"; then
  cat "$OUT/undefined.txt"; echo "STOP: unexpected external runtime symbols" >&2; exit 2
fi
"$CC" -std=c11 -O2 -Wall -Wextra -Werror -Wconversion -fno-stack-protector -I hardware/ac791n/project \
  "$SRC" tests/bbp2_stageS_native.c -o "$OUT/stageS_test"
"$OUT/stageS_test" | tee "$OUT/StageS_Scratch_Restore_Report.txt"
"$CC" -std=c11 -O1 -g -Wall -Wextra -Werror -Wconversion -fno-stack-protector -fsanitize=address,undefined \
  -fno-omit-frame-pointer -I hardware/ac791n/project \
  "$SRC" tests/bbp2_stageS_native.c -o "$OUT/stageS_asan"
"$OUT/stageS_asan"
printf 'PASS: Stage S scratch LOAD codec, UBSan/ASan, no libc; no device access\n'
