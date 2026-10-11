B-BOY FM-1 HARDWARE BETA 6.7 FIX1 — BASS SEQUENCER UI / TRANSPORT PARITY
=====================================================================
Firmware identity: FM-1_977. SOURCE PATCH ONLY. NOT A FLASHABLE IMAGE.

REASON FOR THIS UPDATE
----------------------
Hardware feedback on Beta 6.6 (FM-1_976): Bass sequencer did not display
playback/recording state and bar navigation like the existing A/B/C/FM/DR
sequencer. REC/OVR/WAIT overlapped the large SEQ BASS title. The playhead
only redrew after note triggers, so empty steps appeared stationary.

CHANGES
-------
* Bass sequence header mirrors the native five-track SEQ header:
  SEQ + BASS + tempo + PLAY/STOP (or COUNT) + OFF/REC/OVR/WAIT.
  Status and title no longer share screen coordinates.
* Live BAR current/total and STEP current/total in the new second line.
  Cyan E<number> is the separate selected edit-step location.
* Same 4 x 16 sequencer step grid and orange four-step beat markers;
  brighter bar markers show actual 384-tick bar starts (96 PPQN).
* Yellow playhead advances through BOTH populated and empty steps, using
  the exact global 96 PPQN transport. Updated partial LCD strips only when
  a step changes, not on every clock tick.
* PLAY/STOP, REC/OVR/WAIT and count-in transitions explicitly refresh
  Bass screen immediately (even before a note triggers).
* Bottom controls match legacy layout for grid, swing, length, click,
  count-in, FREE/CURR/QNTZ, note gate, tool and button guidance.
* 4-digit per-step gate percentage (up to 6400) is shown correctly,
  rather than truncating it to three digits.

UNCHANGED
---------
Beta 6.5's ROUND / BOOM BAP / RUBBER / REESE / ACID BITE / DX SLAP
patches, HELD and SUS diagnostic, seventh MSFA FM voice, original six FM
voices, independent drum/sampler voices, mixer, clock service, boot/recovery
and LED behaviour. Beta 6.6's Bass pattern storage, record modes, gate
capture, swing, quantisation, note edits, undo/clear/half/double remain.

RECORD AND PLAY CONTROLS
------------------------
PLAY button: start/stop global transport from Bass SEQ.
REC button while stopped: OFF -> REC -> OVR -> WAIT -> OFF.
   REC: replace first pass, then automatically overdub.
   OVR: overdub without clearing pattern.
   WAIT: start on first Bass keypress.
REC button while playing: toggle Bass overdub recording.
GLO short: global count-in OFF/1/2 bars. GLO long: tools.
ARP: global click. FX: post-record quantise. SELECT short: clear step;
SELECT long: undo. K1 length; K2 edit cursor; K3 BPM; K4 gate.
PRESETS: Bass sequence grid. ALGORITHM: swing.
OCTAVE DOWN: FREE/CURR/QNTZ. OCTAVE UP: Bass lane mute.

BUILD ON YOUR MAC
-----------------
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta67_FIX1_Caption_Layout_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta67*.py' -v
  bash ./scripts/build-hardware-beta67-macos.sh

Expected candidate files:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta67.fwsc
  hardware/ac791n/build/Beta67_Build_Report.txt
  hardware/ac791n/build/Beta67_Preflight.txt

Upload ALL THREE for independent binary audit BEFORE flashing.
Current firmware Beta 6.6 and proven Beta 6.5 / Beta 6.3.1 must be
kept for rollback. DO NOT FLASH until audit approves this candidate.

VALIDATION COMPLETED LOCALLY
----------------------------
25 local C / Python tests (24 passed; 1 Mac-only integration check
skipped). Includes live playhead across empty steps, no redundant redraw,
partial strip masks for old+new steps, PLAY/STOP/count-in redraw, layout
coordinates/labels and prior Beta 6.6 recording/quantisation scenarios.
The Mac-only JieLi cross compile and real-device LCD/CPU performance are
NOT verified on this machine. The feature is still a self-contained Bass
pattern lane sharing the five legacy tracks' global clock and transport,
not an added sixth row inside their five-track selector arrays.

FIX1 (LINKED-PROGRAM CAPTION CHECK)
-----------------------------------
The original Beta 6.7 compilation stopped at an inherited Beta 6.2
post-link assertion: STOP: unexpected legacy poly caption layout in linked app.
This inherited check wrongly assumes that MONO 1 NOTE, POLY 2 NOTES, and
SEQ TOOLS must be adjacent in the linked executable. Beta 6.7's extended
text can reorder or de-duplicate compiled literals. FIX1 matches complete
NUL-terminated caption strings irrespective of their rodata neighbours.
Only a unique old POLY 2 NOTES caption can be changed, by exactly one byte
(ASCII 2 -> 6), and only when the six-note FM UI label is present. A
unique already-correct POLY 6 NOTES caption is left untouched. Duplicate,
conflicting or missing captions still STOP. The original linker, boot,
package, marker, voice-bank, sample-bank and memory checks are retained.
Unused-variable warnings in old Bass/FMX data are harmless and separate.

FIX1 is SOURCE ONLY and must be built on the Mac and independently binary
audited before flashing.
