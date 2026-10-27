#!/usr/bin/env bash
# Stage R — verified project codec, native only; NEVER touches the instrument.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="$PWD/hardware/ac791n/build/stageR"
mkdir -p "$OUT"
SRC="hardware/ac791n/project/bbp2_compact.c"
INCLUDE="hardware/ac791n/project"
CC="${CC:-clang}"
# On macOS (both arm64 and x86_64), Clang can enable stack canaries by
# default even with -ffreestanding -fno-builtin. The host object then imports
# ___stack_chk_guard and ___stack_chk_fail, neither provided by the AC791N
# firmware runtime. Explicitly disable this host-only instrumentation for the
# freestanding check; do NOT permit undefined symbols.
"$CC" -std=c11 -Os -Wall -Wextra -Werror -Wconversion -ffreestanding -fno-builtin \
  -fno-stack-protector -I "$INCLUDE" -c "$SRC" -o "$OUT/bbp2_freestanding.o"
# Verify no undefined runtime/libc dependencies — critical for JieLi pi32v2.
# A failed nm inspection is also a STOP, not an implicit PASS.
if ! command -v nm >/dev/null 2>&1; then
  echo 'STOP: nm symbol inspector missing; cannot verify freestanding object' >&2
  exit 2
fi
if ! nm -u "$OUT/bbp2_freestanding.o" > "$OUT/undefined.txt"; then
  echo 'STOP: nm could not inspect freestanding codec object' >&2
  exit 2
fi
if grep -v '^[[:space:]]*$' "$OUT/undefined.txt" >/dev/null; then
  cat "$OUT/undefined.txt"
  echo 'STOP: BBP2 codec references external functions' >&2
  exit 2
fi
"$CC" -std=c11 -O2 -Wall -Wextra -Werror -Wconversion -I "$INCLUDE" \
  "$SRC" tests/bbp2_compact_native.c -o "$OUT/bbp2_test"
"$CC" -std=c11 -O2 -Wall -Wextra -Werror -Wconversion -I "$INCLUDE" \
  "$SRC" tests/bbp2_filetool.c -o "$OUT/bbp2_filetool"
"$OUT/bbp2_test" | tee "$OUT/StageR_BBP2_Test_Report.txt"
python3 -m unittest discover -s tests -p 'test_stageR_bbp2.py' -v
printf '\nPASS: native codec, compact/worst-case fallback, file-tool + .bboyproj review\n'
printf 'REPORT: hardware/ac791n/build/stageR/StageR_BBP2_Test_Report.txt\n'
