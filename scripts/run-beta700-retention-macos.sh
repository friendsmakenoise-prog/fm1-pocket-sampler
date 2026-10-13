#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 hardware/ac791n/tools/beta700_retention.py preflight || {
  echo 'STOP: offline preflight failed; no USB device access attempted' >&2; exit 2;
}
if [ ! -f "$ROOT/desktop/tools/bboy_beta698_scan.py" ]; then
  echo 'STOP: previous Beta698 read-only scanner missing; no device access attempted' >&2; exit 2
fi
PY=""
for p in python3.13 python3.12 python3.11 python3; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import mido,rtmidi' >/dev/null 2>&1; then
    PY="$p"; break
  fi
done
if [ -z "$PY" ]; then echo 'STOP: working MIDI Python installation not found' >&2; exit 2; fi
printf '\nBETA 7.0.0: READ-ONLY RETENTION AFTER AN ALREADY INSTALLED FW UPGRADE\n'
printf 'Before this command: fully POWER OFF FM-1, power on again and confirm FM-1_994.\n'
printf 'Close Companion; stop playback and release all keys.\n'
printf 'Report will repeat 960 read-only 256-byte observations; NO FLASH WRITES.\n'
printf 'The old Beta698 scanner has a historical FM-1_993 title; it works with FM-1_994.\n\n'
set +e
"$PY" desktop/tools/bboy_beta698_scan.py --max-pages 960 \
  --report "$ROOT/hardware/ac791n/build/Beta700_After_Upgrade_960_Pages.txt"
scan_rc=$?
set -e
python3 hardware/ac791n/tools/beta700_retention.py assess || exit 2
if [ "$scan_rc" -ne 0 ]; then
  echo 'STOP: scan tool exited nonzero; see assessment and partial raw report' >&2
  exit 2
fi
echo 'UPLOAD exactly these THREE files from hardware/ac791n/build:'
echo '  Beta700_After_Upgrade_960_Pages.txt'
echo '  Beta700_Storage_Safety_Assessment.txt'
echo '  Beta700_Preflight.txt'
