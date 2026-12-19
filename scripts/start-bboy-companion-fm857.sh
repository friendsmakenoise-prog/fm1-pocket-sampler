#!/bin/sh
# B304 FM857 experimental firmware Companion 0.3.35; NO FIRMWARE FLASHING.
set -eu
cd "$(dirname "$0")/.."
if ! grep -q 'B-BOY / WEB 0.3.35' web/index.html; then
  echo 'STOP: expected B-Boy Web Companion 0.3.35.' >&2
  exit 1
fi
if ! grep -q 'id==="FM-1_856"||id==="FM-1_857"' web/protocol.mjs; then
  echo 'STOP: exact FM857 identity and FM856 compatibility are missing.' >&2
  exit 1
fi
echo 'B-BOY COMPANION 0.3.35 / FM855, FM856 and FM857 compatible.'
echo 'Always back up complete projects and all original sounds.'
echo 'Restore sounds while transport STOPPED, before pressing PLAY.'
echo 'Stop any older Companion server on 8765 with Ctrl+C first.'
echo 'Open http://localhost:8765/ in Chrome or Edge; confirm WEB 0.3.35 in footer.'
echo 'No firmware flashing is offered from Companion.'
echo 'Press Ctrl+C to stop.'
python3 scripts/serve-bboy-companion.py --check
exec python3 scripts/serve-bboy-companion.py
