#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p hardware/ac791n/build/stageam_candidate
cc -std=c11 -O2 -Wall -Wextra -Werror -I hardware/ac791n/project \
  hardware/ac791n/project/bba_slot.c hardware/ac791n/project/bba_bbx1.c tests/test_bba_slot.c -o hardware/ac791n/build/stageam_candidate/stageam_host_test
hardware/ac791n/build/stageam_candidate/stageam_host_test
python3 scripts/stageam_test_and_source.py --bundle "${1:-$HOME/Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip}" --outdir hardware/ac791n/build/stageam_candidate
