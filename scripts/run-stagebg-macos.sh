#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p hardware/ac791n/build/stagebg_wire
cc -std=c11 -O2 -Wall -Wextra -Werror -Ihardware/ac791n/project \
  hardware/ac791n/project/stagebf_onecopy.c \
  hardware/ac791n/project/stagebg_wire.c \
  tests/stageBG/test_bg_wire.c -o hardware/ac791n/build/stagebg_wire/wire_test
hardware/ac791n/build/stagebg_wire/wire_test
python3 -m unittest discover -s tests/stageBG -p test_python_wire.py -v
python3 scripts/stagebg_source_gate.py
