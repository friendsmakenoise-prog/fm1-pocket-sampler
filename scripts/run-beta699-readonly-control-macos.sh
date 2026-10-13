#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for p in python3.13 python3.12 python3.11 python3; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import mido,rtmidi' >/dev/null 2>&1; then
    exec "$p" "$ROOT/desktop/tools/bboy_beta699_control.py" \
       --firmware "$ROOT/hardware/ac791n/build/FM1_BBoy_Hardware_Beta699.fwsc" \
       --report "$ROOT/hardware/ac791n/build/Beta699_Physical_Read_Control.txt" "$@"
  fi
done
echo 'STOP: Python with mido and python-rtmidi required (as in Beta697 diagnostic)' >&2
exit 2
