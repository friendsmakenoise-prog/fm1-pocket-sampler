#!/usr/bin/env bash
# One consolidated native+Python safety test and review build. NO device I/O.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
# Re-run full Stage N C regression, but no new diagnostic firmware build.
bash ./scripts/run-stageN-project-journal-macos.sh
python3 -m unittest discover -s tests -p 'test_beta896_integration.py' -v
STOCK="${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
REF998="${FM1_BBOY_998:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc}"
REF999="${FM1_BBOY_999:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc}"
for item in "$STOCK" "$REF998" "$REF999"; do
  [[ -f "$item" ]] || { printf 'STOP: missing pinned reference: %s\n' "$item" >&2; exit 2; }
done
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
python3 ./hardware/ac791n/tools/build_beta896_project_bridge.py \
  --stock "$STOCK" --reference998 "$REF998" --reference999 "$REF999"
