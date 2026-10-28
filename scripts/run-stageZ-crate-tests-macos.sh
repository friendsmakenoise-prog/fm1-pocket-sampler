#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 -m unittest discover -s tests/stageZ -p 'test_stageZ.py' -v
python3 scripts/install-companion-crate-v1434.py --check
printf 'PASS: Stage Z native protocol + pinned Companion checks. No USB or firmware writes.\n'
