#!/bin/sh
# B295: FM856 review-candidate Companion 0.3.35 launch. NO firmware flashing.
set -eu
cd "$(dirname "$0")/.."
if ! grep -q 'B-BOY / WEB 0.3.35' web/index.html; then
  echo 'STOP: expected Web Companion 0.3.35 FM856/FM857 review branch.' >&2
  exit 1
fi
if ! grep -q 'id==="FM-1_856"||id==="FM-1_857"' web/protocol.mjs; then
  echo 'STOP: FM856/FM857 exact identity gates missing; no transfers.' >&2
  exit 1
fi
echo 'B295 WEB COMPANION 0.3.35: exact FM856/FM857 identities allowed in source.'
echo 'Review branch only: no physical FM856 protocol acceptance yet.'
echo 'Open http://localhost:8765/ in Chrome or Edge.'
echo 'No firmware flash is offered by this browser Companion.'
echo 'Preserve project and all sound-bank backups before any future trial.'
echo 'Press Ctrl+C to stop the local server.'
python3 scripts/serve-bboy-companion.py --check
exec python3 scripts/serve-bboy-companion.py
