#!/bin/sh
# B295: FM856 review-candidate Companion 0.3.32 launch. NO firmware flashing.
set -eu
cd "$(dirname "$0")/.."
if ! grep -q 'B-BOY / WEB 0.3.32' web/index.html; then
  echo 'STOP: expected Web Companion 0.3.32 FM856 review branch.' >&2
  exit 1
fi
if ! grep -q 'id==="FM-1_856"' web/protocol.mjs; then
  echo 'STOP: FM856 exact identity gate missing; no transfers.' >&2
  exit 1
fi
echo 'B295 WEB COMPANION 0.3.32: exact FM856 identity allowed in source.'
echo 'Review branch only: no physical FM856 protocol acceptance yet.'
echo 'Open http://localhost:8765/ in Chrome or Edge.'
echo 'No firmware flash is offered by this browser Companion.'
echo 'Preserve project and all sound-bank backups before any future trial.'
echo 'Press Ctrl+C to stop the local server.'
exec python3 -m http.server 8765 --bind 127.0.0.1 --directory web
