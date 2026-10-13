#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for p in python3.13 python3.12 python3.11 python3; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import mido, rtmidi' >/dev/null 2>&1; then
    echo "Host MIDI Python: $p"
    exec "$p" "$ROOT/desktop/tools/bboy_beta697_probe.py" --report "$ROOT/hardware/ac791n/build/Beta697_Physical_Flash_Probe.txt" "$@"
  fi
done
echo 'STOP: Could not find a Python with mido and python-rtmidi.' >&2
echo 'Use the same Python packages as your working Companion v0.9.' >&2
echo 'For example: python3.13 -m pip install --user mido python-rtmidi' >&2
exit 2
