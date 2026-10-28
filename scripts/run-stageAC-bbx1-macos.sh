#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)";cd "$ROOT"
mkdir -p hardware/ac791n/build
CC="${CC:-clang}"
"$CC" -std=c11 -Wall -Wextra -Werror -O2 -fno-stack-protector \
  tests/stageAC/bbx_receipt_cli.c -o hardware/ac791n/build/stageAC_receiver_native
python3 tests/stageAC/test_receipt.py
"$CC" -std=c11 -Wall -Wextra -Werror -Wno-unused-function -O2 -fno-stack-protector \
 tests/stageAC/test_service_bridge.c -o hardware/ac791n/build/stageAC_usb_bridge_native
hardware/ac791n/build/stageAC_usb_bridge_native
# Verify the exact patch locations in the actual compiled FM790 source if present.
python3 tests/stageAC/test_source_gates.py
python3 -m py_compile hardware/ac791n/tools/beta903_stageac_controls.py hardware/ac791n/tools/build_beta903_stageac.py
bash -n scripts/build-beta903-fm791-macos.sh
