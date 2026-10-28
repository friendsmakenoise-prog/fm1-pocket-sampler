#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests/stageAG -p 'test_*.py' -v
printf 'PASS: Stage AG local vault, lossless ROM samples, geometry and replacement policy. NO USB/FLASH operations.\n'
