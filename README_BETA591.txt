FM-1 B-BOY HARDWARE BETA 5.9.1 -- AUTO-REFRESH VOICE METERS
===========================================================
STATUS: source patch candidate only. Not yet flashed or hardware-tested.
Product identity: FM-1_964
Parent: user-tested six-voice Beta 5.9 (FM-1_963)

BUG CONFIRMED FROM SOURCE
The performance footer's VPEK, HPEK and FMUS meters read live peak state,
but the LCD only refreshes a strip after a page/control-dirty event. Changing
K1 MODE marks the entire page dirty, explaining why readings appeared to
change when flicking modes. K1 also resets the peak measurements, so using it
during a test makes the result ambiguous.

FIX
- The existing SYNTH PERFORMANCE control service compares VPEK / HPEK / FMUS
  with the values rendered most recently and requests an update of ONLY the
  bottom (y=216..239) status strip if any peak changed.
- The footer renderer acknowledges the new readings ONLY when strip nine is
  actually rendered. No repeated refresh requests once readings are caught up.
- The original bb903_ui_service gate (notes || !bb40_audio_idle() || !due)
  is explicitly verified and not edited. LCD DMA is NEVER forced while keys
  are held or audio is active. The prior audio-declick protection remains.
- Hence the new peak figures should appear AUTOMATICALLY after releasing
  keys and waiting for the release tails to end, not while holding notes.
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
unzip -o ~/Downloads/FM1_BBoy_Beta591_Auto_Refresh_Meters_Source_Patch.zip -d .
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

Local source tests: 44 run, 40 passed, 4 environment-dependent skips.
Your Mac should run additional historical-source regressions. The device build
and hardware behaviour have not yet been validated.
This ZIP contains NO precompiled/flashable firmware. Independent audit of the
actual macOS-compiled FWSC and its report/preflight is mandatory.
