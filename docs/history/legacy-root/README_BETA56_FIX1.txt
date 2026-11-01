FM-1 B-BOY BETA 5.6 FIX1 -- FOUR VOICE CHORDS
================================================

Corrects the original Beta5.6 builder STOP:
  Beta56 four-note helper placement: source anchor count 2, expected 1

ROOT CAUSE:
Beta4.9 and later contain a bb49_perf_map() forward declaration AND
its full definition. The first Beta5.6 patch mistakenly required the
function signature to appear once. FIX1 selects the actual definition by
its opening brace, and explicitly checks there is only one body.

INSTALL (save ZIP in ~/Downloads first):
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta56_4Voice_Chord_Source_Patch_FIX1.zip -d .
python3 -m unittest discover -s tests -p 'test_beta5[56]*.py' -v
bash ./scripts/build-hardware-beta56-macos.sh

CHANGES TO BETA5.6 ONLY:
- hardware/ac791n/tools/build_beta56.py (prototype-aware anchor)
- tests/test_beta56_four_voice_chords.py (3 extra regression tests)
- scripts/build-hardware-beta56-macos.sh (unchanged from previous ZIP)

EXPECTED:
- Beta56 own suite: nine local tests passed, including compiled C bounds
- Existing Beta55 regression tests must also pass on your Mac
- Hardware compilation, linker checks, preflight and firmware audit are
  still required before Beta56 can be flashed

All original Beta55 FIX4 files remain unchanged. Keep tested Beta55
firmware available as rollback.

DO NOT FLASH until all 3 files are reviewed independently:
hardware/ac791n/build/FM1_BBoy_Hardware_Beta56.fwsc
hardware/ac791n/build/Beta56_Build_Report.txt
hardware/ac791n/build/Beta56_Preflight.txt
