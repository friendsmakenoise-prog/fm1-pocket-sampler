#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 ./scripts/report-beta878-resources.py
