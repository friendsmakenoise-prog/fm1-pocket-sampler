B-BOY FM-1 HARDWARE BETA 6.1B FIX1 / FM-1_967
EXTENDED HIGH CHORD/ARP PITCH + LIVE DRUM HALF/DOUBLE
======================================================

CANDIDATE SOURCE OVERLAY. DO NOT FLASH WITHOUT INDEPENDENT .FWSC AUDIT.

BASE: hardware-verified Beta 6.1A (FM-1_966); installer and stock V15
firmware remain on your Mac. This ZIP contains only three overlay files +
this README; it never replaces stock firmware, UBOOT or recovery partitions.

FIX1 (10 OCT 2026) — COMPILER SCOPE CORRECTION
* Fixed all 10 six-note metadata operations so octave and MIDI assignment
  both occur INSIDE a braced for(uint32_t k...) loop.
* Corrects 14 Mac pi32v2 clang errors: undeclared identifier 'k'.
* Adds native-C compilation of exact emitted loop bodies plus a negative
  regression test that verifies the old unbraced construct fails.
* No changes to MIDI/chord/ARP or deferred drum resize algorithms, DSP,
  preserved routing/boot gates, source bank or firmware target identity.

WHAT'S NEW
1. Synth CHORD and ARP can sound chord tones ABOVE the top physical key.
   Up to six actual MIDI pitches are generated from a held root, even if
   their interval positions would exceed logical key index 26. No octave
   folding. Existing six independent FM oscillators and DSP are retained.
2. Internal overflow tones get bounded spare 0..26 voice tokens, with
   explicit 1..127 MIDI pitches attached. Printed ARP recordings and
   six-note FM sequencer steps retain real MIDI pitches through note-on,
   release, undo, quantize, half/double, clearing and MIDI octave shifting.
3. ARP UP/DOWN order is by actual MIDI pitch, not virtual voice-token ID.
4. On GLO DRUM TOOLS while PLAYing, SELECT queues HALF/DOUBLE. The action
   commits at the NEXT 96-PPQN bar boundary (384 ticks), just before the
   eight-lane drum dispatcher. It works even if REC / OVR is still active;
   recorded drum hits are snapshotted for undo. STOP cancels a queued action.
   LCD says RESIZE NEXT BAR while pending. Existing 1-4 bar limits and
   128-hit-per-lane limits remain.
5. RETAINED: 6 voice FM engine, existing 128 presets, independent drum
   lanes, source-bank audio, five-bus mixer, VPEK/HPEK/FMUS, cooperative LCD,
   pinned recovery and flash geometry.

KNOWN LIMITS / EXPERIMENTAL
* The physical key scanner and six-voice limit are unchanged. This is an
  extended MIDI pitch pilot for generated CHORD/ARP and recorded notes,
  NOT an unrestricted 128-pitch per-step polyphonic event architecture.
* Overflow notes borrow unused 27-bit logical note IDs. While multiple
  independent FM sequences and live generated chords overlap, two
  otherwise different MIDI pitches may require the same logical token.
  Such edge cases remain experimental; stop testing if notes stick.
* USER CHORD capture is still from 2-6 physically held keys, and the
  saved intervals follow the current performance octave.
* An invalid DRUM HALF/DOUBLE (e.g. HALVE one bar, more than 128 hits
  after DOUBLE) stays subject to existing hard bounds. The tool may
  close without changing the pattern when a bound is reached.
* MIDI export/persistence beyond the current RAM sequencer is not added.

INSTALL OVERLAY TO YOUR MAC CHECKOUT
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta61B_Extended_Pitch_Live_Drum_Tools_FIX1_Source_Patch.zip -d .

RUN TESTS / BUILD
  python3 -m unittest discover -s tests -p 'test_beta61b*.py' -v
  python3 -m unittest discover -s tests -p 'test_beta61a*.py' -v
  bash ./scripts/build-hardware-beta61b-macos.sh

UPLOAD, BEFORE FLASH:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta61B.fwsc
  hardware/ac791n/build/Beta61B_Build_Report.txt
  hardware/ac791n/build/Beta61B_Preflight.txt

HARDWARE TEST PLAN (AFTER THE .FWSC IS INDEPENDENTLY APPROVED)
1. Keep known-working Beta 6.1A recovery firmware available.
2. Cold boot and confirm POLY, drums, sequencer click and VPEK/HPEK/FMUS.
3. In CHORD/MAJOR, root key 24 and key 26 must produce three audible notes
   (not one); test OCT0, OCT+1, OCT-1.
4. Capture a six-note USER chord. Record it, release keys at different
   times, then transpose live keyboard to confirm recording holds pitch.
5. Test ARP UP/DOWN on top notes; there must be no initial full-chord burst.
   PRINT a few high ARP notes, then replay with hands off keyboard.
6. In SEQ DRUM, create one bar, enter GLO tools, select DOUBLE while PLAY
   (including after recording has entered OVR). Pattern should double
   on the next bar boundary, repeating all eight drum lanes correctly.
7. Try HALF during playback, plus STOP just before a pending operation.
8. Test UNDO only after leaving active recording, and verify no missing
   hits or note hangs. Try simultaneous FM sequence and live high chord.

LOCAL VALIDATION: inherited tests and five new tests PASS on Linux native C;
these DO NOT substitute for the pinned JieLi firmware compile and binary
checks. Do not flash this source ZIP. Source changes are experimental.
