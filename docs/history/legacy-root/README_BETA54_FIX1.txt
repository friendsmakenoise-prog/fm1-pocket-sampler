MVAVE FM-1 B-BOY — BETA 5.4 FIX1 / SOURCE CANDIDATE ONLY
===========================================================
Hardware baseline: verified Beta 5.3 FM-1_956 (must retain rollback).
Candidate identity: FM-1_958 (same Beta 5.4 identity; FIX1 source correction).

FIXES IN THIS SOURCE PATCH
--------------------------
1. pi32v2 C compile failure: BB54_FACTORY_COUNT now has one #define,
   placed before the PRESETS selector function that references it. The
   later definition in the packed-voice code is removed fail-closed.
2. Mixer/page freeze after around a minute: bb903_ui_service uses the
   existing signed-32-bit deadline check, then refreshes its reference
   timestamp after a successful due check. With the original code, a
   stale deadline can flip sign after half the tick counter range.
   This conservative fix does not touch the LCD DMA engine, SPI state,
   audio stream, sequencer or pattern data.
3. New tests: exact compiler declaration order, fixture source transform,
   native-C timer rollover and existing Beta54/531/53/521/52 regressions.

The LED observation is not yet proven to share the LCD freeze cause. LED
states still update from the normal-loop code; hardware validation is needed.

INSTALL ON TOP OF EXISTING BETA 5.4 SOURCE (Mac)
----------------------------------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta54_Source_Patch_FIX1.zip -d .
python3 -m unittest discover -s tests -p 'test_beta54_*.py' -v
bash ./scripts/build-hardware-beta54-macos.sh

Upload ALL THREE produced files before flashing:
hardware/ac791n/build/FM1_BBoy_Hardware_Beta54.fwsc
hardware/ac791n/build/Beta54_Build_Report.txt
hardware/ac791n/build/Beta54_Preflight.txt

The hardware pi32v2 compiler is not available in this analysis container.
Host tests are not a substitute for complete target compile and binary audit.
DO NOT FLASH until the uploaded FWSC independently passes preflight/audit.

AFTER APPROVAL: TEST LONG-IDLE MIXER
-----------------------------------
1. Enter Mixer, keep it open for >3 minutes with sequencer running if desired.
2. Move K4 FM and another fader, confirm percentages and audio bus change.
3. Toggle white-key FM/DR mutes, confirm both LED and channel audio change.
4. Repeat while stopped and while busy drum/synth patterns run.
5. Check that preset selection 001..128 and MONO sequencer both behave.
6. If frozen again, note whether mixer AUDIO/LED still respond while LCD is
   static, and approximate elapsed time since entering Mixer or last input.

No factory sample/voice data, flash geometry, protected boot regions or
A/B/C source audio were intentionally changed from previous Beta 5.4 source.
Full original bank loaded from pinned 16KB Git SHA-verified reference.
