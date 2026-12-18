#!/bin/sh
# B281: local-only FM855 Companion launcher; no flash and no MIDI traffic.
set -eu
cd "$(dirname "$0")/.."
if ! grep -Eq 'B-BOY / WEB 0\.3\.(31|32|33)' web/index.html; then
  echo 'STOP: expected Web Companion 0.3.31, 0.3.32 or 0.3.33. Run git pull on the FM855 feature branch.' >&2
  exit 1
fi
if ! grep -q 'id==="FM-1_855"' web/protocol.mjs; then
  echo 'STOP: FM855 exact identity guard missing; Companion not safe to use.' >&2
  exit 1
fi
echo 'B281 FM855 COMPANION: Web 0.3.31/32/33 exact identity PRESENT.'
echo 'Open http://localhost:8765/ in Chrome or Edge.'
echo 'No firmware flash is offered by this browser Companion.'
echo 'Restore after FM855 installation, before PLAY. Keep device idle during transfers.'
echo 'Press Ctrl+C here to stop the local server.'
exec python3 -m http.server 8765 --bind 127.0.0.1 --directory web
