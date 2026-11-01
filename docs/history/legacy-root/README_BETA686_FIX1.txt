FM-1 B-BOY BETA 6.8.6 FIX1 - LFO BPM DECLARATION ORDER
=======================================================

SYMPTOM (Mac JieLi pi32v2/clang):
  bboy_beta43.c:14501/14504/14508: use of undeclared identifier 'bb430_bpm'

ROOT CAUSE:
  The shared LFO RUNTIME C block is inserted at the early Bass state anchor,
  before the generated source declares the shared bb430_bpm variable.
  Early bb686_update_rate() therefore cannot resolve bb430_bpm.

CORRECTION:
  Change the early function to bb686_update_rate(uint32_t bpm), referencing
  that argument instead. The existing normal_loop() (which already knows
  bb430_bpm) now calls bb686_update_rate(bb430_bpm).
  No timing values, DSP coefficients, modulation controls, memory layout,
  firmware identity, screen layout or boot packaging logic are changed.

THIS IS A TWO-FILE OVERLAY FOR THE PREVIOUS Beta686 SOURCE PATCH.
If you have already unzipped the first Beta686 source ZIP, use these commands:

  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta686_FIX1_LFO_BPM_Declaration_Source_Overlay.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
  bash ./scripts/build-hardware-beta686-macos.sh

CONTENTS:
  hardware/ac791n/tools/beta686_shared_lfo.py  (corrected)
  tests/test_beta686_shared_lfo.py             (+declaration regression)
  README_BETA686_FIX1.txt

VALIDATION ON GENERATING HOST:
  87/87 inherited + updated offline regression tests pass.
  Standalone C smoke test compiled and executed with clang -std=c11 -Wall
  -Wextra -Werror with the BPM global deliberately declared AFTER the
  LFO functions; it passes. This is NOT a complete JieLi firmware build.

TARGET: FM-1_983 (Beta 6.8.6), same as the original source patch.

DO NOT FLASH until Mac compile succeeds and firmware + build report +
preflight have been uploaded and independently audited. Our important
physical rollback remains FM-1_980.
