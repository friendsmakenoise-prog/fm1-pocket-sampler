B-BOY BETA 6.0 FIX1 — SIX-NOTE USER CHORD + SEQUENCER + ARP START GUARD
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
- ARP start: an actively held ARP takes ownership of the FM note output
  from the first tick, suppressing any already-stored FM chord masking it.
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
  unzip -o ~/Downloads/FM1_BBoy_Beta60_Six_Note_Chord_Sequencer_FIX1_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta5[6789]*.py' -v
  python3 -m unittest discover -s tests -p 'test_beta60*.py' -v
  bash ./scripts/build-hardware-beta60-macos.sh

FIX1 ALSO REPAIRS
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
