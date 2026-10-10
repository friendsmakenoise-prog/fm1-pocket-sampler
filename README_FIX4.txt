FM-1 B-BOY HARDWARE BETA 5.5 FIX4 — FULL MIXER SIGNAL PATH
==========================================================
Issue addressed:
  STOP: drum sample changed 12_RIM.wav

Root cause:
  The Beta 5.5 four-voice FM_RENDER replacement bypassed the original
  post-FM buses entirely. With --gc-sections, the dormant drum samples
  disappeared from the link. The existing binary validation correctly
  detected the first missing sample (RIM). The unrelated warning about
  BB46_FACTORY_NAMES being unused does not cause this error.

Change:
  Apply the original Beta 5.4 output order after the safe four-voice sum:
    FM channel level/mute -> drum bus -> click -> A/B/C chop bus ->
    audition bus -> shared master gain -> 24-bit final clipping.
  All paths use existing inherited functions and sample payloads.
  The original strict linked-bank checks remain active and untouched.
  The FIX3 note-on linker retention is preserved.

Install (assumes Beta 5.5 FIX3 is installed in the project):
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta55_Source_Patch_FIX4.zip -d .
  python3 scripts/install-beta55-fix4.py && python3 -m unittest discover -s tests -p 'test_beta55_*.py' -v
  bash ./scripts/build-hardware-beta55-macos.sh

This ZIP contains the incremental FIX4 installation script and host tests;
not an executable firmware. Beta 5.4 is never modified. FIX3 builder is
backed up before modification. There is no flash approval from host tests.

If the JieLi build succeeds, send firmware .fwsc + build report + preflight
for independent review BEFORE any device flashing.
