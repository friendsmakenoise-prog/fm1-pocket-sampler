#!/usr/bin/env bash
# Stage AH / FM-1_793: REVIEW-ONLY build. Forward pinned firmware references
# through the full Stage AF -> AC -> W -> V inherited JieLi build chain.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

STOCK="${FM1_STOCK_V15:-$ROOT/hardware/ac791n/reference/FM-1.fwsc}"
REF998="${FM1_BBOY_998:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc}"
REF999="${FM1_BBOY_999:-$ROOT/hardware/ac791n/build/FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc}"
AF_BUNDLE="$ROOT/hardware/ac791n/build/Beta904_FM792_Voice_Dedup_Review_Bundle.zip"
AF_FW="$ROOT/hardware/ac791n/build/FM1_BBoy_Beta904_FM-1_792_VoiceDedup_REVIEW_ONLY.fwsc"

for ref in "$STOCK" "$REF998" "$REF999" "$AF_BUNDLE" "$AF_FW"; do
  if [[ ! -f "$ref" ]]; then
    printf 'STOP: pinned build reference missing: %s\n' "$ref" >&2
    exit 2
  fi
done

export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
python3 hardware/ac791n/tools/build_beta905_stageah.py \
  --stock "$STOCK" \
  --reference998 "$REF998" \
  --reference999 "$REF999"
