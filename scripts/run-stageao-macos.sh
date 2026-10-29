#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
BUNDLE="$HOME/Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip"
OUT="hardware/ac791n/build/stageao_link"
[ -f "$BUNDLE" ] || { echo "STOP: missing pinned Beta905 reference ZIP in Downloads";exit 1; }
[ -f hardware/ac791n/build/stagean_link/StageAN_Link_Report.txt ] || { echo "STOP: Stage AN linker output missing";exit 1; }
[ -f hardware/ac791n/build/stageam_candidate/StageAM_SeedA_OFFLINE_NOT_TO_FLASH.bin ] || { echo "STOP: Stage AM sample image missing";exit 1; }
# Never update/flash the device from this script.
python3 scripts/stageao_build.py --repo .
python3 - <<'PY'
import sys
from pathlib import Path
sys.path.insert(0,'scripts')
from stageao_package import sha
src=Path('hardware/ac791n/build/stageam_candidate/StageAM_SeedA_OFFLINE_NOT_TO_FLASH.bin').read_bytes()
assert len(src)==77824 and sha(src[1024:])=='621b3aa4de9beaa4217b85a0bbbebed27ccbe8427cb9483ed658d43536659205'
Path('hardware/ac791n/build/stageao_link/StageAO_SampleA_Original.ulaw').write_bytes(src[1024:])
PY
python3 scripts/stageao_package.py --bundle "$BUNDLE" --linked-app "$OUT/StageAO_FM794_APP_REVIEW_ONLY.bin" --sample-a "$OUT/StageAO_SampleA_Original.ulaw" --output-dir "$OUT"
python3 scripts/stageao_selftest.py
printf '\nREVIEW ONLY. Do NOT install Stage AO.\n'
