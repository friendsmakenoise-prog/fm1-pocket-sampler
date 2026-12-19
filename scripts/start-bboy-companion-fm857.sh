#!/bin/sh
# B304 FM857 experimental firmware Companion 0.3.34; NO FIRMWARE FLASHING.
set -eu
cd "$(dirname "$0")/.."
if ! grep -q 'B-BOY / WEB 0.3.34' web/index.html; then
  echo 'STOP: expected B-Boy Web Companion 0.3.34.' >&2
  exit 1
fi
if ! grep -q 'id==="FM-1_856"||id==="FM-1_857"' web/protocol.mjs; then
  echo 'STOP: exact FM857 identity and FM856 compatibility are missing.' >&2
  exit 1
fi
echo 'B-BOY COMPANION 0.3.34 / FM855, FM856 and FM857 compatible.'
echo 'Always back up complete projects and all original sounds.'
echo 'Restore sounds while transport STOPPED, before pressing PLAY.'
# A previous Companion (or another local service) may already occupy 8765.
# Choose a free localhost-only port instead of stopping any running process.
PORT=$(python3 - <<'PY'
import socket
import sys

for port in range(8765, 8776):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", port))
        print(port)
        break
    except OSError:
        continue
else:
    sys.exit("STOP: localhost ports 8765-8775 are all unavailable")
PY
)
if [ "$PORT" != 8765 ]; then
  echo "Port 8765 is in use; leaving that process alone."
fi
echo "Open http://localhost:$PORT/ in Chrome or Edge."
echo 'No firmware flashing is offered from Companion.'
echo 'Press Ctrl+C to stop.'
exec python3 -m http.server "$PORT" --bind 127.0.0.1 --directory web
