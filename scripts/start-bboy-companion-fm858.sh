#!/bin/sh
# B318 review-only FM858 Companion 0.3.36 — no firmware updater or device writes on launch.
set -eu
cd "$(dirname "$0")/.."
if ! grep -q 'B-BOY / WEB 0.3.36' web/index.html; then
  echo 'STOP: expected B-Boy Companion Web 0.3.36.' >&2
  exit 1
fi
if ! grep -q 'id==="FM-1_857"||id==="FM-1_858"' web/protocol.mjs; then
  echo 'STOP: exact FM857/FM858 identity gates missing.' >&2
  exit 1
fi
echo 'B-BOY COMPANION 0.3.36 / FM855, FM856, FM857 and FM858 compatibility review.'
echo 'No firmware flashing is offered here; FM858 hardware trial is NOT approved.'
echo 'Back up current FM857 complete projects and A/B/C, drums, DX7/Bass first.'
echo 'Stop playback before any transfer; preserve all original sound backups.'
echo 'Stop an earlier server on port 8765 with Ctrl+C; no automatic process killing.'
echo 'Open http://localhost:8765/ in Chrome or Edge; confirm WEB 0.3.36 in footer.'
echo 'Press Ctrl+C to stop this local Companion server.'
python3 scripts/serve-bboy-companion.py --check
exec python3 scripts/serve-bboy-companion.py
