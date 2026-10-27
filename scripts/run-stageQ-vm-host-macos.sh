#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p hardware/ac791n/build
cc -std=c11 -Os -Wall -Wextra -Werror -Wconversion -ffreestanding -Ihardware/ac791n/project tests/bbvm_store_native.c hardware/ac791n/project/bbvm_store.c -o hardware/ac791n/build/bbvm_stageq_host
./hardware/ac791n/build/bbvm_stageq_host
