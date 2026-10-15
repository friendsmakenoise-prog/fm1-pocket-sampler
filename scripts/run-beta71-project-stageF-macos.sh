#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
python3 "$ROOT/hardware/ac791n/tools/beta71_stage_f_evidence.py" --repo "$ROOT"
