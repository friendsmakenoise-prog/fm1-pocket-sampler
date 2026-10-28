#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 -m unittest discover -s tests/stageAA -p 'test_*.py' -v
python3 -m py_compile companion/bboy_crate.py companion/bboy_devicelink.py scripts/install-companion-crate-link-v1435.py
python3 scripts/install-companion-crate-link-v1435.py --check
printf 'PASS: Stage AA source, read-only MIDI protocol, pinned installer; no hardware writes.\n'
