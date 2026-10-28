#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p hardware/ac791n/build/stagean_link
python3 scripts/stagean_relink.py --repo . --bundle "$HOME/Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip" 2>&1 | tee hardware/ac791n/build/stagean_link/StageAN_Compiler_Log.txt
