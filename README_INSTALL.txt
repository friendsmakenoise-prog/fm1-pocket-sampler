FM-1 B-Boy Beta 4.8 FIX4 source overlay — 2026-10-09

Use same four-command Mac workflow as Beta 4.7.1:

  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta48_Source_Patch_FIX4.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta48_*.py' -v
  bash ./scripts/build-hardware-beta48-macos.sh

Expected candidate files:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta48.fwsc
  hardware/ac791n/build/Beta48_Build_Report.txt
  hardware/ac791n/build/Beta48_Preflight.txt

Firmware identifies as FM-1_949 (8 ASCII bytes). This is a direct overlay of
4.7.1 FIX2; do not rename output or reuse previously built fwsc.

IMPORTANT: upload all THREE generated files for independent binary checks
BEFORE flashing. The C unit tests validate the timing helpers locally but do
not demonstrate real AC791N audio timing, hardware control behavior or OTA.

FIX2: The full Beta 4.4 safety validator now receives a temporary source copy with only its obsolete mono route normalised. The actual 4.8 C source stays polyphonic. Separate negative tests reject a missing or duplicated poly route.

FIX4: Correct the earlier Beta 4.7 materialisation-time validator, which
ran BEFORE Beta 4.8's explicit post-build validation. Its retained-payload
check expected both an obsolete mono SYNTH keyboard route and mono FM
sequencer note-on call. On a temporary in-memory copy only, adapt these two
legacy assertions after validating the real two-voice route, FM step dispatch
and independent note-off scheduler. The unchanged legacy array/bank/sampler/
drum checks continue to execute. The actual C firmware source is NOT changed
by this fix. An executable regression test reproduces the exact old STOP and
checks reject unsafe polyphonic route mutations.

FIX4: Adapt the final Beta 4.3.2 FM/drum validation copy in Beta 4.8 main(). The original validator remains fully active (including PCM/sample/DRUM checks). Its single obsolete monophonic SYNTH call is normalised only in memory after checking the real polyphonic route. Added exact upstream-validator regression test (runs on Mac where build_beta432.py exists).

FIX5: Keep the four poly sequencing entry points as non-inlined, used functions so the Jieli ELF symbol checks are satisfied after compiler optimisation. Audio and sequencing algorithms unchanged. Run the same four command workflow.
