FM-1 B-BOY EDITION -- HARDWARE BETA 5.9 FIX1: SIX-VOICE DIAGNOSTICS
================================================================
Status: MAC CROSS-BUILD CANDIDATE ONLY. Do not flash before independent audit.
Firmware identity: FM-1_963
Parent: hardware-tested Beta 5.8 / FM-1_962

WHY
Beta 5.8 yielded encouraging user-measured FMUS peaks (1:1108 us, 2:1996,
3:2045, 4:2500, 5:2553, 6:2553; complete arrangement ~3400 us), but peak
hold and long envelope tails can obscure whether all six distinct note slots
are concurrently used. This patch adds separate peak counters.

LCD / SYNTH PERFORMANCE FOOTER (240 x 240)
 VPEK 0      HPEK 0      FMUS 0000
  ^           ^          ^
  Max active  Max held   Max measured render microseconds / audio half
  six-op      voice      (~5805 us deadline, ~4060 us preferred 70% target)
  envelopes   slots

VPEK includes release tails: e.g. six sounding slots while only four held.
HPEK counts simultaneously allocated/held pitches, excluding release tails.
Both counters range 0..6. Each is sampled once per 64-sample FM render block,
not for every output sample. FMUS is the inherited, unchanged timer.

RESET FOR EACH TRIAL
1. In SYNTH PERFORMANCE select POLY (K1 MODE) and a recognizable piano patch.
2. Release all keys, wait for sound tails to end.
3. Turn K1 once away from the current mode, and turn it back to POLY.
   This clears VPEK, HPEK and FMUS together; initial FMUS may register idle
   processing even with zero held voices. Do not change K1 during test.
4. Hold exactly 1, 2, 4 and finally 6 DIFFERENT physical keys in independent
   trials. Release keys before reading the LCD; record VPEK, HPEK and FMUS.
5. With all 6 held, target HPEK=6 and VPEK=6. Run busy 16-drum and A/B/C
   arrangement with six keys held, record the three values again.
6. If UI stalls, pops, crackles or stuck notes appear, stop and restore Beta58.

ONLY MODIFICATIONS TO LIVE C
- 2 volatile uint8_t peak counters + a short bounded once-per-64-sample helper
- 1 telemetry call AFTER original six-voice active-envelope calculation
- 2 counter resets added after Beta58's existing K1/FMUS reset
- bottom performance footer displays VPEK / HPEK / FMUS
- eight already-owned product/feature tags and firmware identity FM-1_963

NO CHANGE TO
- 6-voice allocator, note-on/off, 64-bit voice mix, output gain/routing
- 4-note CHORD and 2-note recorded FM sequencer event constraints
- Beta57 selected drum-lane Replace/WAIT recording and undo
- 16-drum kit, 128 factory FM presets, original A/B/C loops and mixer
- DSP overflow/feedback safety, stock UBOOT, recovery, flash partitions

BUILD FROM YOUR MAC (after downloading ZIP to ~/Downloads)
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta59_Voice_Peak_Diagnostics_Source_Patch_FIX1.zip -d .
python3 -m unittest discover -s tests -p 'test_beta5[6789]*.py' -v
bash ./scripts/build-hardware-beta59-macos.sh

EXPECTED THREE OUTPUT FILES -- UPLOAD ALL BEFORE FLASH
hardware/ac791n/build/FM1_BBoy_Hardware_Beta59.fwsc
hardware/ac791n/build/Beta59_Build_Report.txt
hardware/ac791n/build/Beta59_Preflight.txt

HOST VALIDATION
10 targeted tests: 9 passed and 1 skipped locally because the full historical
Beta55 source was not available in the container. Combined Beta56-59 suite:
34 tests, 31 passed + 3 skips (all full-Mac source-dependent). Mac should
run those inherited checks with the local Beta55 builder/source and C compiler.
The real JieLi cross-build, memory budget and binary audit remain pending.

FIX1 - MAC REGRESSION FIXTURE ONLY (10 OCT 2026)
------------------------------------------------
Original 5.9 Mac test failed in test_actual_Beta55_source_mac_if_available:
  STOP: expected unique function static __attribute__((noinline,used)) void bb_audio_service(void)
The source-fragment test fixture synthesises a miniature C application. It
previously supplied a fake bb_audio_service definition only for the local
synthetic case, not the Mac's Beta55-fragment case. Both mini-fixtures now
include that TEST-ONLY stub, plus a regression checking it is protected
unchanged. The actual hardware builder sources are byte-identical to the
original Beta5.9 ZIP; the firmware's real audio_service is not stubbed.

INSTALL ZIP: FM1_BBoy_Beta59_Voice_Peak_Diagnostics_Source_Patch_FIX1.zip
Run the usual tests and build-hardware-beta59-macos.sh. If all pass, upload
firmware plus build report and preflight BEFORE flashing.
