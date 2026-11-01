FM-1 B-BOY HARDWARE BETA 5.9.1 -- AUTO-REFRESH VOICE METERS
===========================================================
STATUS: source patch candidate only. Not yet flashed or hardware-tested.
Product identity: FM-1_964
Parent: user-tested six-voice Beta 5.9 (FM-1_963)

FIX1 (source-check correction + diagnostic strip throttling)
The original 5.9.1 build stopped at "inherited audio/LCD safety guard is
missing" because its validator expected an obsolete Beta 4.0.3 LCD idle gate.
Beta 4.3.2 deliberately REPLACED that rule with the proven all-page
cooperative 240x24 strip scheduler, subsequently improved in 5.2.1 and 5.4.
FIX1 verifies the CURRENT safety gates (due-time, wrap rebase, DMA-ready,
cooperative audio service and strip preparation) rather than the removed rule.
The complete bb903_ui_service() function remains BYTE-IDENTICAL.

Beta59's peak counters change internally without dirtying the LCD screen.
K1 MODE marks the page dirty, explaining the apparently frozen numbers; it
also resets the peak counters, so it must not be used while measuring.

FIX
- SYNTH PERFORMANCE detects changed VPEK/HPEK/FMUS, waits until physical
  keys and all six FM envelopes plus sampler audio are idle, then requests ONLY
  the bottom (y=216..239) status strip.
- It never re-marks an already dirty or prepared footer strip: this avoids
  starving the existing nonblocking LCD-DMA transfer with repeated invalidation.
- The footer renderer snapshots values ONLY when strip nine is rendered.
- The CURRENT 4.3.2+ bb903_ui_service() scheduler is verified byte-for-byte
  unchanged, including LCD-ready, due-time, DMA and cooperative audio guards.
  That underlying scheduler can update OTHER pages during active audio;
  only new diagnostic requests are deferred until all voices are idle.
- When sequencer/drum/sample playback remains busy, STOP playback and allow
  tails to end to see the final diagnostic readings.
- K1 still resets all three counters. Use it once before each test and do
  not move K1 again until the measurements are read.

PRESERVED BYTE-EXACT AT C FUNCTION LEVEL
- Entire 6-voice FM renderer/allocator/voice release/priority logic
- Original bb_audio_service() and bb903_ui_service() LCD DMA/idle scheduler
- Beta57 selected-pad drum Replace, 16-drum kit, A/B/C sample playback
- Beta56 four-note live chord and two-note FM sequencer record semantics
- Original banks, 128 FM factory voices, five-channel mixer, boot/USB recovery
- Entire inherited Beta59 build safety and stock firmware preflight chain

INSTALL SOURCE ZIP (save in ~/Downloads)
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta591_Auto_Refresh_Meters_Source_Patch_FIX1.zip -d .
python3 -m unittest discover -s tests -p 'test_beta5[6789]*.py' -v
bash ./scripts/build-hardware-beta591-macos.sh

UPLOAD ALL THREE BEFORE ANY NEW FLASH
hardware/ac791n/build/FM1_BBoy_Hardware_Beta591.fwsc
hardware/ac791n/build/Beta591_Build_Report.txt
hardware/ac791n/build/Beta591_Preflight.txt

EXPECTED HARDWARE TEST (after independent binary audit)
1. Boot firmware FM-1_964. Verify normal boot, recovery and all controls.
2. SYNTH PERFORMANCE, POLY. Release all keys; let tails become silent.
3. Turn K1 to another mode, then back to POLY to clear counters.
4. Play a six-note chord, release, leave K1 alone and wait for tails.
5. VPEK and HPEK should update automatically (goal 6/6) and FMUS should show
   the measured peak without mode switching. Check with drums and A/B/C too;
   stop the arrangement to give the protected idle-only LCD scheduler time.
6. No pops/dropouts or recovery issues. Roll back to working Beta59/Beta58
   if display or audio becomes unstable.

FIX1 local regression tests: 45 run, 41 passed, 4 Mac-only skips.
The full Mac build plus independent firmware package audit is required.
Your Mac should run additional historical-source regressions. The device build
and hardware behaviour have not yet been validated.
This ZIP contains NO precompiled/flashable firmware. Independent audit of the
actual macOS-compiled FWSC and its report/preflight is mandatory.
