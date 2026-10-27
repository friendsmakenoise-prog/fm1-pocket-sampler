#!/usr/bin/env bash
# REVIEW only; no updater, USB service or raw write operation.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 hardware/ac791n/tools/build_beta899_staget.py
