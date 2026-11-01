B-BOY BETA 6.8.8 FIX1 -- FM sample boundary clip guard correction
==============================================================

Apply this SMALL overlay on top of the original Beta6.8.8 source patch.
It replaces exactly two files:
  hardware/ac791n/tools/beta688_fm_gain.py
  tests/test_beta688_fm_gain.py

Root cause:
  The original FM renderer in build_beta55.py contains:
      if(sum<(-0x800000LL))sum=-0x800000LL;
  The Beta688 source validation was looking for a different but mathematically
  equivalent spelling of the assignment, containing additional parentheses.
  That caused a false alarm (STOP: FM sample boundary clip changed) *before*
  compilation. Our toy regression fixture repeated the typo, so it passed.

FIX1 requires the EXACT original lower-bound syntax. It DOES NOT weaken the
24-bit clipping limit, move the gain stage, change DSP, or modify any
pre-existing firmware feature. Two new targeted regression tests check the
real source spelling and reject genuine clip mutations.

Mac commands:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta688_FIX1_FM_Clip_Guard_Source_Overlay.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
  bash ./scripts/build-hardware-beta688-macos.sh

Expected FM-1_985; still CANDIDATE until a successful JieLi build, firmware
and reports independent audit, and physical device test. Do not flash on a
passing Python suite alone. Previous Beta687 FM-1_984 hardware working.
