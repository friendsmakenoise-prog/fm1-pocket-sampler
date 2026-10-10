BETA 5.5 FIX2 UPDATE
========================
See README_FIX2.txt for correction of inherited mono-handoff source gate.

B-BOY EDITION -- HARDWARE BETA 5.5 FIX1 (FM-1_959)
================================================

STATUS: SOURCE BUILD CANDIDATE. DO NOT FLASH BEFORE INDEPENDENT FWSC AUDIT.

Based directly on the firmware Beta 5.4 FIX1 (FM-1_958) that the user
confirmed working on physical Mvave FM-1 hardware, including 128 presets,
original BB-01 16-drum kit, 16 independent drum sequencer lanes, five-channel
mixer, MONO sequencer constraints and LCD wrap fix.

NEW (FM PERFORMANCE):
* Up to FOUR independent six-operator FM voices in POLY mode. Original
  primary + second voice states retained; two extra static voice slots added.
  These are computed serially through the same proven MSFA operator engine.
* When >4 notes are requested, preserve one physically held anchor and use
  newest-note priority for the others. All four notes retain independent
  operators, envelopes and releases.
* Released slots can be reused immediately without silently dropping a new
  note. The previous slot's last output is faded into the new note over 64
  samples when replacing an ongoing release tail.
* Operator core: saturating 32-bit accumulations and defined modulo phase
  addition replace potential undefined signed arithmetic/wrap noise.
* Output: 64-bit accumulation, progressive two/three/four-voice headroom,
  and explicit 24-bit output clipping. A single note retains original gain.
* Preset 006 'Organ 2' and all other mixed-case voice names are converted to
  upper case FOR THE LCD ONLY. Original 128 * 128-byte VMEM bank untouched.
* Existing MONO single-note rule, CHORD/ARP behaviour and two-note-per-step FM
  sequencer are retained. Increasing LIVE polyphony does NOT raise maximum
  stored notes per FM sequencer step above two.

KNOWN LIMITATIONS / CAUTIONS:
* Four 6-operator voices approximately double FM DSP work vs Beta 5.4 and
  have NOT been benchmarked on physical AC791N in this environment.
* The pop-free transition is a short sample-continuity ramp, not a separate
  voice crossfade. Audible artefacts may remain for some difficult patches.
* Original factory patches have widely varying timbre and loudness. Automatic
  DSP saturation may alter timbre at extreme feedback/modulation amplitudes.
* No promise of 4-voice CPU headroom during 16-lane drums + A/B/C playback.
* Current patterns and settings still do not persist over power-off.
* User-reported 'preset bleed' remains to be verified by controlled listening.
  A released prior preset may naturally remain audible during a patch switch;
  the FM voice structs snapshot parameter state on note-on.

FIX1: The synth-page keybed caption transformation now anchors to the genuine
Beta 5.4 "PRESETS = 128 FACTORY PATCHES" label, not the obsolete
"2-VOICE KEYBED TEST" string. Added a regression fixture for that mistake.

BUILD ON MAC (the BETA 5.4 FIX1 source patch MUST already be installed):
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta55_Source_Patch_FIX1.zip -d .
python3 -m unittest discover -s tests -p 'test_beta55_*.py' -v
bash ./scripts/build-hardware-beta55-macos.sh

BUILD OUTPUTS -- upload all THREE for independent safety review:
hardware/ac791n/build/FM1_BBoy_Hardware_Beta55.fwsc
hardware/ac791n/build/Beta55_Build_Report.txt
hardware/ac791n/build/Beta55_Preflight.txt

FIRST PHYSICAL TEST (only after binary audit/clearance):
1. Preset 006: confirm display says ORGAN 2 (not O 2).
2. PIANO 4: single key, two held keys, then three and four held keys.
   Check for white-noise-like bursts, lost notes or audible clipping.
3. BASS1/SYN BASS1: confirm MONO mode stays single-note.
4. Play four-note chord with busy 16-pad drum sequence + sampler loop;
   check if the FM-1 audio crackles or display/LEDs stop responding.
5. Try notes while one long-release patch is still fading; listen for gaps
   and click artefacts.
6. Identify whether patch bleed occurs while PRESETS is untouched or only
   when switching presets with a note held; note specific preset numbers.
7. Keep Beta 5.4 FWSC for immediate rollback if audio becomes unstable.

This patch does not write to stock firmware or device flash directly. The
normal macOS toolchain generates a CANDIDATE which must be audited separately.
