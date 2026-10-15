#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 hardware/ac791n/tools/beta71_stage_h_ownership_audit.py
