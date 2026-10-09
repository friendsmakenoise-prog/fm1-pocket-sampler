FM-1 B-BOY BETA 4.7 - TWO VOICE LIVE KEYBOARD PILOT
====================================================

This is an EXPERIMENTAL source overlay for the hardware-proven Beta 4.6 FIX1.
It is NOT a compiled firmware file, NOT a standalone firmware repository, and
has NOT yet been run through the full JieLi/AC791N compiler. Do not flash it
until the firmware, report, and preflight have been reviewed independently.

DEPENDENCIES
============
- Existing fm1-pocket-sampler checkout with *working* Beta 4.6 FIX1 source
- Frozen original V15 FM-1.fwsc in hardware/ac791n/reference/
- Existing pinned SLOOP/JieLi toolchain and Docker if required by current Mac
- Preserve proven Beta 4.6 and Beta 4.5 firmware as independent rollback files

INSTALL / BUILD
===============
1. Extract this ZIP into the ROOT of your existing repository.
2. On your Mac, run:
   cd ~/Documents/GitHub/fm1-pocket-sampler
   python3 -m unittest discover -s tests -p 'test_beta47_*.py' -v
   bash ./scripts/build-hardware-beta47-macos.sh
3. If successful, upload these files for verification (DO NOT FLASH YET):
   hardware/ac791n/build/FM1_BBoy_Hardware_Beta47.fwsc
   hardware/ac791n/build/Beta47_Build_Report.txt
   hardware/ac791n/build/Beta47_Preflight.txt

WHAT IS NEW
===========
- On HOME > SYNTH, with the global sequencer STOPPED, up to two held FM keys
  can sound simultaneously, using two independent instances of the unchanged
  six-operator msfa synthesis engine.
- No new voice parameters, oscillator approximations, envelope math or bank
  edits. The eight true factory VCED patches remain identical to Beta 4.6.
- Independent key-up/release for each allocated voice. Releasing voices are
  allowed to finish; no hard voice stealing of audible voices.
- Second voice rendered serially in existing audio scheduler and summed via
  a widened signed 64-bit path. No audio-clock or DMA buffer modifications.
- Page changes release both held keyboard voices safely.
- Existing 4.6 source/sample bank/diagnostic gate chain is inherited and run.

EXPLICIT LIMITS (IMPORTANT)
===========================
- The FM SEQUENCER is still MONOPHONIC: one note event per step. Hold-note
  capture, quantise, swing and sequence timing are preserved, not expanded.
- When global transport is running, SYNTH keyboard uses the proven monophonic
  routing; this avoids competing over the sequencer's existing primary voice.
- A third simultaneous keyboard key is ignored until released/repressed.
  We deliberately DO NOT steal an audible/releasing voice in this pilot.
- Two simultaneous voices could clip more easily on loud presets; start with
  moderate master volume and listen for distortion.
- No polyphony performance guarantee yet. CPU headroom and any underruns
  must be assessed on the physical hardware during combined playback.
- Pitch EG, pitch/amp LFO and DX controllers are still incomplete, as in 4.6.
- Project save remains unsupported. No VM flash writes have been introduced.

FIRST HARDWARE CHECK (AFTER REVIEW ONLY)
========================================
1. Piano, Organ and Pad: compare single-note timbre and levels to Beta 4.6.
2. With transport stopped, hold two notes simultaneously; both should sound.
3. Release just the first note: only the second should remain held.
4. Hold a third key: expect it to be ignored while both voice slots are busy.
5. Release all keys and allow sound tails to finish; try new notes.
6. Start metronome + FM sequencer + A/B/C sample tracks and drums; listen
   for clicks/dropouts/timing changes. Transport intentionally returns to
   monophonic input in this beta.
7. Test HOME/SEQ navigation and recovery only using the standard procedure.

If this pilot passes, subsequent versions can expand the scheduler for
polyphonic FM chord events and carefully benchmark more simultaneous voices.
