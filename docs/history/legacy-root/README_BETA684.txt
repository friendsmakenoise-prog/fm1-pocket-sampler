B-BOY EDITION — HARDWARE BETA 6.8.4 (FM-1_981)
==================================================
SOURCE PATCH ZIP — NOT FLASHABLE FIRMWARE

SOURCE BASELINE
Beta 6.8.3 (FM-1_980), successfully installed and verified on user's FM-1.
This remains the protected rollback point. Do not replace its archive or
physically flash any un-audited new candidate.

WHAT THIS CANDIDATE CHANGES
1. BASS performance screen follows the SYNTH ARP-button workflow:
   - On the BASS MAIN page, ARP opens/closes a dedicated BASS PERF screen.
   - On BASS PERF: ALGORITHM toggles MONO <-> ARP.
   - With ARP enabled, PRESETS alternates UP / DOWN patterns.
   - K1 = Bass level; K2 = SEQ/ARP note gate; K3 = ARP rate
     (1/32, 1/16, 1/8) when ARP is on, BPM when MONO is on.
   - K4 = Bass makeup gain.
   - Bass selected patch/preset stays unchanged when changing MONO/ARP.
   - On BASS MAIN: PRESETS browse the existing six Bass patches,
     K1 level and K4 gain remain available. ARP mode/rate editing is no
     longer hidden behind the main-page ALGORITHM/K3 encoders.
   - The BASS SEQ page is still entered with SEQ; its ARP button still
     controls the metronome. Returning from SEQ restores the Bass PERF
     page if it was previously open.
   - Leaving BASS for HOME closes the PERF overlay.
2. SYNTH: replace the obsolete visible 2-VOICE RETRIGGER 4.7.1 label
   with FM SYNTH. The actual historic retrigger fix is retained.
3. LED mappings: page-aware SEQ, REC, SELECT, GLO, ARP, OCT DOWN/UP states
   now include the dedicated BASS SEQ page; ARP lights when BASS PERF open.
   The Mixer Bass mute key (note key 9, LED 14+9) now reflects its state.
   Existing drum selected-pad indication, sample/chop key feedback and
   metronome/FX semantics are retained. FX remains OFF when not latched,
   since it currently performs a momentary quantise, not an insert.

INTENTIONALLY UNCHANGED
- Current six Bass timbres; no new 50-patch bank in this candidate.
- Bass envelope/attack/click, DSP, audio interrupts or timing.
- FM factory bank, A/B/C samples, 16 drum samples, independent sequencers,
  bar/step counters, all recording/transport paths.
- GPIO/key debouncing, adaptive LED scan duty or brightness parameters.
- Factory V15 boot/recovery/OTA and flash filesystem outside the app.
- Beta6.8.3 checked-in rollback candidate FM-1_980 remains unchanged.

YOUR FOUR TERMINAL COMMANDS
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta684_Bass_Performance_LED_Parity_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
bash ./scripts/build-hardware-beta684-macos.sh

AFTER A SUCCESSFUL MAC BUILD SEND THESE THREE FILES BEFORE FLASHING
hardware/ac791n/build/FM1_BBoy_Hardware_Beta684.fwsc
hardware/ac791n/build/Beta684_Build_Report.txt
hardware/ac791n/build/Beta684_Preflight.txt

VALIDATION
62 offline unit tests pass (49 inherited Beta68/682/683 + 13 new tests).
Standalone clang -std=c11 syntax check passed for the new Bass PERF render.
No JieLi hardware target compiler or official V15 stock image in this
sandbox: the Mac must perform the actual compile, link, pack and preflight.
DO NOT FLASH until the .fwsc and both reports have been independently audited.

POSSIBLE USER TESTS ON THE REAL FM-1 AFTER BINARY AUDIT
- BASS main ARP toggles PERF on/off; ARP LED follows.
- PERF ALGORITHM MONO <-> ARP; PRE UP/DOWN; K1/2/3/4 behaviour.
- Preset selection persists through mode switches.
- SEQ opens Bass sequencer, ARP there toggles click only, SEQ/REC/GLO/
  SELECT/OCT lamps show meaningful states; STEP17+ still advances.
- SYNTH has no obsolete 4.7.1 caption and Synth ARP is unchanged.
- MIXER physical key 9 mute/LED behaviour and five existing mute keys.
- DRUM selected/muted pad LEDs; A/B/C chop/track lights.
- Stress-test simultaneous FM 6 voice + Bass + drums + A/B/C without
  changing foreground LED scan timing.
