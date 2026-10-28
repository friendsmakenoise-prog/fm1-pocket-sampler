#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 tests/stageAH/test_stageah.py
python3 tests/stageAH/test_nested_build_hooks.py
python3 tests/stageAH/test_launcher_reference_args.py
python3 tests/stageAH/test_exact_relocation_gate.py
python3 tests/stageAH/test_stagep_exact_carry.py
