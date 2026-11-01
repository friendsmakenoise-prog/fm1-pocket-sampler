B-BOY BETA 6.4.1 FIX1 — HOME GUARD REPAIR
==================================================

Firmware target: FM-1_972. SOURCE PATCH ONLY. Do not flash before independent
firmware audit. The last hardware-flashed Beta 6.4 identity is FM-1_971;
Beta 6.3.1 FM-1_970 remains the previous tested functional baseline.

BUG REPORTED ON BETA 6.4 HARDWARE
The BASS tile is drawn on Home but cannot be selected by cycling the
original four Home destinations. In the previous source, BASS was mapped to
selector index 4 (fifth position), while visibly drawn as the third tile.
The inherited Home navigation did not have a dedicated five-item C regression.

FIX
- Explicit Home encoder cycle through FIVE items, with forward/reverse wrap.
- Match selector order to actual displayed tile order:
    0 SAMPLER | 1 SYNTH | 2 BASS | 3 DRUM | 4 MIXER.
- Entry actions route these five positions to their corresponding pages.
- Bass -> Bass Sequencer -> Bass still uses the proven Beta 6.4 hook.
- Battery indicator remains at lower-right of Home.
- Bass DSP, six factory-generated Bass presets, ARP, 64-step lane,
  the original six-voice FM synth, sixteen drum pad levels, existing LED
  scanning, and recovery code are UNCHANGED from Beta 6.4.
- Full generated-source checks require exact five-item C functions, fail
  closed if an older Home implementation is found, and preserve the pinned
  official V15 flash-packing/preflight checks.

CHANGED FILES
 hardware/ac791n/tools/build_beta641.py
 scripts/build-hardware-beta641-macos.sh
 tests/test_beta641_home_navigation.py
 tests/test_beta641_open_seq_regression.py

MAC INSTALL
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_Beta641_Home_Navigation_Source_Patch.zip -d .
 python3 -m unittest discover -s tests -p 'test_beta641*.py' -v
 bash ./scripts/build-hardware-beta641-macos.sh

MAC BUILD OUTPUTS
 hardware/ac791n/build/FM1_BBoy_Hardware_Beta641.fwsc
 hardware/ac791n/build/Beta641_Build_Report.txt
 hardware/ac791n/build/Beta641_Preflight.txt

BEFORE FLASHING: upload ALL THREE above for independent binary/resource/boot
review. Do not use the untested candidate on the device until audited.

AFTER AUDIT AND CONTROLLED FLASH
 Cycle the Home selector forward: SAMPLER -> SYNTH -> BASS -> DRUM -> MIXER
 -> SAMPLER. Select BASS, confirm keys make sound. Press SEQ to enter its
 64-step lane and SEQ again to return to BASS. HOME returns to the launcher.
 Then test Bass preset changes and Bass alongside your drum pattern.

LOCAL SOURCE VALIDATION
 Eight targeted tests: 7 pass, 1 Mac-complete-checkout import smoke test
 skipped in isolated container. Native C11 tests compile the exact Home
 selector/page entry and Beta4.4-compatible Bass SEQ navigation. Existing
 Beta6.4 engine regression: 14 passed, 1 skipped locally. The full pinned
 JieLi pi32v2 build cannot be done in this environment.

FIX1 FOR 2026-10-10 MAC SOURCE STOP:
  STOP: Beta641 inherited Home control changed: bb430_mark_page();
The parent Home redraw strategy is not an invariant. The previous overlay
rejected a valid generated C handler because it did not have this exact call.
FIX1 validates the unique Home encoder read and selector writes; replaces
only the complete function definition. It does not alter audio, recovery,
clock, presets, bass synthesis or firmware identity (FM-1_972).
The new source-overlay tests check both a mark_page-based and mark_full-based
Home handler, plus deliberate invalid-handler rejection.

MAC REBUILD: unzip FIX1 archive instead of the original beta641 archive and
run the same test/build commands. Please provide the new 6.4.1 FWSC and both
reports for audit. DO NOT flash directly from a source-only patch.
