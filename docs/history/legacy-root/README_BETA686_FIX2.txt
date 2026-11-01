FM-1 B-BOY BETA 6.8.6 FIX2 - JIELI 64-BIT DIVISION LINKER FIX
================================================================

SYMPTOM (Mac JieLi pi32v2/ld):
  normal_loop: undefined reference to __udivdi3
  relocation truncated to fit: R_PI32V2_LONG_JUMP_23M2

CAUSE:
  Earlier LFO update_rate() calculated a 64-bit phase increment and divided
  by a variable 64-bit rate denominator. This requires the __udivdi3 runtime
  helper, which is absent from the pinned JieLi firmware link.

FIX:
  Preserve 44.1 kHz / 64-sample-block timing, but calculate the LFO phase
  increment using only 32-bit multiplication and right shifts:
      step = bpm * mul[rate] * 103884u
      rate 1/1: step >>= 2; rate 1/2: step >>= 1
  The 103884 constant approximates the original 103884.31857... coefficient.
  Timing differs by less than 5 parts per million for every available rate
  over the supported BPM range 40..240. Worst 32-bit intermediate is
  199457280 (< 2^32), so there is no overflow.
  This also clamps BPM to the supported 40..240 range before calculation.

TESTED:
  * 88/88 offline inherited + new tests (Python unittest)
  * Host C target i386-none-elf, -Os (matching firmware optimisation):
      FIX1 version -> unresolved __udivdi3
      FIX2 version -> NO unresolved helper symbols (nm -u is empty)
  * i386-none-elf -O1/-O2/-Oz also show no unresolved helper symbols.
  * This is NOT a successful JieLi firmware build or device test.

CONTENTS:
  hardware/ac791n/tools/beta686_shared_lfo.py
  tests/test_beta686_shared_lfo.py
  README_BETA686_FIX2.txt

INSTRUCTIONS: Apply on top of original Beta686 + FIX1 files.
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta686_FIX2_LFO_32Bit_Link_Source_Overlay.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
  bash ./scripts/build-hardware-beta686-macos.sh

TARGET IDENTIFIER: FM-1_983 (unchanged)
EXPECTED REPORTS:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta686.fwsc
  hardware/ac791n/build/Beta686_Build_Report.txt
  hardware/ac791n/build/Beta686_Preflight.txt

STOP IF THE MAC BUILD FAILS. DO NOT FLASH until actual firmware,
report and preflight have been uploaded for independent binary review.
FM-1_980 remains the protected hardware-tested rollback.
