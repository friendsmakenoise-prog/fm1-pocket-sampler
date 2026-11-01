B-BOY FM-1 BETA 6.1A / FM-1_966
================================
SYNTH OCTAVE CONTROL PILOT — NOT YET THE FULL EXTENDED-PITCH ENGINE

Source overlay on the hardware-tested Beta 6.0 (FM-1_965) builder. The user
must build on the Mac with the pinned AC791N compiler + official V15 firmware.
Do not flash a new candidate until its .fwsc + build/preflight reports have
been independently audited. Retain Beta 6.0 and Beta 5.9.1 for rollback.

IMPLEMENTED IN THIS PILOT
-------------------------
* On SYNTH or SYNTH PERFORMANCE, OCT- and OCT+ buttons shift incoming FM pitches
  one octave at a time, restricted to -2..+2; key pitch range is MIDI 29..103
  (the old base physical range was 53..79).
* On both pages, a small OCT UP2 / OCT UP1 / OCT 0 / OCT DN1 / OCT DN2 indicator
  shows the current transpose setting.
* Note-on caches the MIDI pitch per note-ID. Note-off uses that cached pitch,
  so releasing a note after a transpose change does not compare against the
  wrong MIDI key.
* Sequence notes acquire a small octave sidecar at recording. This value is
  used at step playback instead of the current live octave. Per-step octave
  data follows FM CLEAR, selected-step clear, UNDO, QUANTIZE and HALF/DOUBLE.
* If transport is stopped, OCT +/- re-routes held notes using existing
  release and six-voice allocation, avoiding stuck notes.
* In SEQ mode, OCT buttons retain their previous timing/mute assignments.
* DSP, FM six-voice allocator, ARP priority route, drums, A/B/C, LCD-DMA,
  bootloader, stock flash map, and USB recovery are not modified by overlay.

IMPORTANT LIMITATIONS
---------------------
* THE 27-BIT CHORD NOTE POOL IS NOT YET EXTENDED. A high physical root in CHORD
  mode can STILL clip generated notes that exceed key index 26. OCT controls
  make the same high musical chord accessible by playing a root 12 keys lower
  with OCT UP1: e.g. physical key 24 (clipped), versus key 12 + OCT UP1 (full
  major chord with the same sounding root). Replacing the 27-bit note mask
  with distinct virtual musical pitch IDs is a separate, larger next stage.
* Two occurrences of the SAME physical key in DIFFERENT octaves within ONE
  sequencer step are still one note ID. Do not rely on them as independent
  simultaneous notes; the future extended-pitch engine must resolve this.
* Existing sequencer notes, drums and six-voice engine are preserved, but the
  new transposition and note metadata are not hardware tested yet.

INSTALL SOURCE PATCH
--------------------
From your Mac's repo root:

  unzip -o ~/Downloads/FM1_BBoy_Beta61A_Octave_Pilot_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta5[6789]*.py' -v
  python3 -m unittest discover -s tests -p 'test_beta60*.py' -v
  python3 -m unittest discover -s tests -p 'test_beta61a*.py' -v
  bash ./scripts/build-hardware-beta61a-macos.sh

If build and preflight complete, upload (DO NOT FLASH YET):
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta61A.fwsc
  hardware/ac791n/build/Beta61A_Build_Report.txt
  hardware/ac791n/build/Beta61A_Preflight.txt

HARDWARE CHECKS AFTER INDEPENDENT AUDIT
---------------------------------------
1. SYNTH and SYNTH PERFORMANCE page OCT +/- both work (reaches -2..+2).
2. POLY at OCT 0 matches Beta 6.0 sound; -1 and +1 shift by 12 semitones.
3. Hold a note, change octave, release: no stuck note or loud pop.
4. With transport stopped, PLAY six-note USER CHORD at a middle key.
5. Record notes at OCT 0 and OCT UP1 on different SEQ steps; change octave
   while stopped; replay: both steps should retain the recorded pitch.
6. Check FMUS, VPEK, HPEK and existing drum, ARP and six-note recorded chords.
7. SEQ page OCT buttons must retain their previous timing/mute functions.

STATUS: SOURCE CANDIDATE ONLY; JieLi MAC BUILD AND PHYSICAL AUDIT PENDING.
