BETA 6.0 FIX5 — Actual inherited FM take-clear source anchor fixed
- Beta4.8 already replaced the one-note FM take-clear with a two-note
  clear block including bb48_note2 and bb48_gate2. FIX4 incorrectly matched
  the removed one-note line, causing an intentional STOP on your Mac.
- FIX5 extends that exact two-note clear block with the four new note slots;
  note slots 1 and 2 are reset byte-for-byte as before.
- Repaired the local source-overlay fixture to use the actual Beta4.8
  two-slot clear (not fabricated pre-Beta4.8 code). The negative test rejects
  the obsolete version, reproducing the original STOP correctly.
- Entire local inherited suite: 41 passed, 4 skipped requiring Mac source;
  Beta6.0 checks: 5 passed incl native-C tests and full fixture.
- No change to six-voice DSP, drum, LCD, USB updater, or boot partitions.

BETA 6.0 FIX5 — Beta4.8 two-note take-clear preserved + six-note extension
- Removed obsolete 4-note capability-label rewrite from Beta6.0 source overlay.
  Beta5.8 and Beta5.9 replaced the old 220px text with FMUS/VPEK/HPEK.
- Explicit byte-for-byte check of Performance UI apart from 2-4 -> 2-6
  capture-help text, plus checks for VPEK/HPEK/FMUS redraw snapshot.
- Corrected synthetic fixture to reflect the real inherited Beta5.9.1
  footer rather than inventing an obsolete label. Previous FIX3 tests were
  incorrectly allowing this source-anchor bug to escape.

B-BOY BETA 6.0 — SIX-NOTE USER CHORD + SEQUENCER + ARP START GUARD
===============================================================

Baseline: hardware-confirmed Beta 5.9.1 (FM-1_964).
Next identity: FM-1_965.

WHAT THIS BUILD CHANGES
- USER CHORD captures up to 6 held physical keys via SELECT while in CHORD.
- Live CHORD, MAJOR/MINOR, etc. can emit up to 6 distinct FM pitches.
- FM sequencer supports up to 6 notes per step: existing 2 note slots plus 4
  bounded sidecars, all statically allocated.
- Notes 1..6 have independent recorded key-down/key-up gate durations.
- Six-note steps survive FM track clear, first-pass REC/WAIT, step clear,
  undo, post-quantise and pattern half/double.
- ARP start: the existing bounded priority accumulator suppresses stored
  FM notes while ARP owns physical keys, without changing bb48_drive().
- Switching K1 performance modes immediately re-routes held notes; previously
  held POLY/CHORD notes are no longer left sounding ahead of the ARP.
- Existing six-voice FM audio renderer, VPEK/HPEK/FMUS diagnostics, idle LCD
  refresh, drum Replace (selected pad only), mixer, samples and USB recovery
  are left unmodified. The ARP route and performance mode-change handler ARE
  deliberately modified to address the reported opening-chord issue.

NOT IN THIS BUILD
- A new per-note manual gate editing selector. Hardware FM NOTE gate nudge
  remains on the first sequencer note. Live-recorded six notes retain their
  individually measured held durations.
- Changing factory samples, adding FX, expanding polyphony beyond 6,
  storage/save/load or flash partitions.

LOCAL TESTS
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta60_Six_Note_Chord_Sequencer_FIX5_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta5[6789]*.py' -v
  python3 -m unittest discover -s tests -p 'test_beta60*.py' -v
  bash ./scripts/build-hardware-beta60-macos.sh

FIX3 ALSO REPAIRS
- Moves the ARP takeover guard to the existing bb50_priority_mask() function
  while keeping the working bb48_drive() C definition byte-for-byte unchanged.
- Validates the original priority function is modified ONLY in its note mask,
  then rechecks the inherited LCD/DSP/drum functions and FM drive.
- Removes the fragile exact-drive-body gate which was stopping Mac builds;
  inherited source validation remains mandatory and fail-closed.
- Extra test verifies equivalent inherited drive call spelling works, while
  changed voice-priority behaviour still fails closed.
- Corrects the native C pre-roll test and the full synthetic-source fixture.

FIX2 ALSO REPAIRED
- Updates the FM/ARP drive safety guard to recognise the *actual* Beta 5.0
  bb50_priority_mask() path, not the obsolete Beta 4.9 direct-OR route.
- Retains the bounded six-voice priority allocator in both ARP and POLY modes.
- Updates the regression fixture to reproduce Beta 5.0 routing; adds a
  six-note USER capture help text without altering the Performance meters.

FIX1 PREVIOUSLY REPAIRED
- Invalid sequencer-stop signature in the Beta6.0 inherited definition guard.
- Capacity macro ordering before the C recording arrays.
- Adds actual C regression for ARP start with held chord plus sequenced notes.

The test suite intentionally requires existing Beta 5.9.1 source-overlay and
regression-test files. On this assistant-side environment, the pinned JieLi
compiler and official V15 source firmware are not present. Therefore this ZIP
is NOT a compiled or independently flashed firmware file.

UPLOAD BEFORE FLASHING
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta60.fwsc
  hardware/ac791n/build/Beta60_Build_Report.txt
  hardware/ac791n/build/Beta60_Preflight.txt

Keep the functioning Beta 5.9.1 (FM-1_964) for rollback. Never flash before
we independently inspect the three generated artifacts.

INITIAL HARDWARE TEST PLAN, AFTER INDEPENDENT BIN AUDIT
1. Confirm FM-1_965 boot/recovery, no audio click or LCD regression.
2. Hold and capture 2..6-note USER chords; check VPEK/HPEK reaches six.
3. Play six notes on FM SEQ page with no transport, note-by-note releases.
4. REC: record six distinct notes simultaneously, release at unequal times;
   verify all six play back and gate lengths differ.
5. ARP pre-roll: select ARP, hold 6 keys while stopped and running;
   confirm NO full-chord strike before the first arpeggiated note.
6. OVR: add notes to a partially populated FM step; ensure original notes
   aren't overwritten. Seventh note should not corrupt existing six.
7. WAIT first pass and Replace must clear only the FM take; drum pads retained.
8. FM clear step, undo, quantise, double then half, verify all voices remain.
9. Six FM + drums + A/B/C samples stress test; note peak FMUS/VPEK/HPEK.
10. If anything sticks, drops, fails to boot or exceeds audio deadline, stop
   testing and roll back to hardware-tested Beta 5.9.1.

