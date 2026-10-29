#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/stageap_test.py --repo . --out hardware/ac791n/build/stageap_host
