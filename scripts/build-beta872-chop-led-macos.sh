#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 ./scripts/report-beta872-resources.py
