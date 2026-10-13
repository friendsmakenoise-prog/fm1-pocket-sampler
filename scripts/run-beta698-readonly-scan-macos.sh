#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for p in python3.13 python3.12 python3.11 python3; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import mido,rtmidi' >/dev/null 2>&1; then
    exec "$p" "$ROOT/desktop/tools/bboy_beta698_scan.py" --report "$ROOT/hardware/ac791n/build/Beta698_Physical_VM_Page_Survey.txt" "$@"
  fi
done
echo 'STOP: Python with mido and python-rtmidi is required (same as working Beta697 diagnostic)' >&2
exit 2
