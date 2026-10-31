#!/usr/bin/env bash
# Stage BA / Companion v0.14.38 — NO firmware flashing or device I/O.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
printf '[1/3] FM-1_803 three-slot real-C receipt, safety and installer tests\n'
python3 -m unittest discover -s tests/stageBA -v
printf '[2/3] Syntax and write-lock guard\n'
python3 - <<'PY'
from pathlib import Path
root=Path('.')
for name in ('bboy_crate.py','bboy_live_803.py','bboy_swap_policy_803.py',
             'bboy_swap_staging.py','bboy_swap_manager.py'):
 p=root/'companion'/name
 compile(p.read_bytes(),str(p),'exec')
s=(root/'companion/bboy_live_803.py').read_text()
assert 'proto.OP_ACTIVATE' in s and 'Destructive BBX1 command not implemented' in s
assert 'FM-1_803' in (root/'companion/bboy_crate.py').read_text()
print('PASS: 0.14.38 source compiles; FM803 sound receipt and staging remain guarded')
PY
printf '[3/3] Check actual installed 0.14.37 app — does not modify it\n'
python3 scripts/install-companion-fm803-v1438.py --check
printf '\nSTAGE BA CHECK PASS. Optional installation: python3 scripts/install-companion-fm803-v1438.py --install\n'
