#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 tests/stageAF/test_voice_dedup.py
python3 tests/stageAF/test_link_equivalence_gate.py
python3 tests/stageAF/test_fix4_validator_identity.py
python3 -m py_compile hardware/ac791n/tools/beta904_stageaf_controls.py hardware/ac791n/tools/build_beta904_stageaf.py
printf 'PASS: Stage AF source/voice/shadow/restore audit. No device or firmware writes.\n'
