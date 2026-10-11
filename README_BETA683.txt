B-BOY EDITION - HARDWARE BETA 6.8.3 (FM-1_980)
===================================================
SOURCE PATCH ZIP - NOT FLASHABLE FIRMWARE

PURPOSE
Match ALL sequencer screens to the working Sample A screen photographed
on the FM-1: top SEQ/BPM/transport/REC row, BAR + STEP + E edit row,
4x16 grid, and four lower information/control rows.

WHAT CHANGES (DISPLAY ONLY)
- Sample A/B/C and FM: KEEP the exact existing, working Sample A reference
  renderer and its existing FM note-event editor; no changes needed.
- Every independent Drum pad lane: preserve selected pad name, BAR/STEP/E,
  128-step/4-bar capacity, individual pattern/grid/swing/mute, hit tally,
  and physical per-pad level; add the Sample A style click ON/OFF, click
  division, CI (count-in), timing mode, K1-K4 control legend and lower help.
- Drum header spacing: the longest names (e.g. SHAKER) clear the BPM and
  transport labels. HITS count is abbreviated to a compact top-status tally.
- Bass sequencer: shift BPM/transport away from the BASS title, show the
  complete K1 LEN/K2 STEP/K3 BPM/K4 GATE help row, and match the Sample A
  global-function footer. Preserve gate, swing, click, count-in, timing,
  mute, pattern length, edit position and BAR/STEP/E counters.
- Existing GLO tools pages remain distinct, because their on-screen
  confirmation actions need to stay visible. FM NOTE edit retains its
  specialised note-event/gate controls.

NO CHANGES TO
- Drum/Sample/FM/Bass note, voice or audio DSP.
- Sequencer clock, events, gate, swing, quantisation, record modes,
  transport, encoder or button behaviour.
- Bootloader, stock recovery/OTA, user storage and sample banks.
- Beta 6.8 FIX1 two-strip refresh (STEP 17->18 and beyond).
- Beta 6.8 FIX2C removed obsolete POLY 6 NOTES string.

PARENT / IDENTITY
Install over your existing Beta 6.8 FIX2C checkout, on which your
successfully built FM-1_979 hardware firmware was based. New ID FM-1_980.

YOUR FOUR MAC TERMINAL COMMANDS
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta683_All_Sequencer_UI_Parity_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
bash ./scripts/build-hardware-beta683-macos.sh

AFTER SUCCESSFUL BUILD, UPLOAD ALL THREE BEFORE FLASH
hardware/ac791n/build/FM1_BBoy_Hardware_Beta683.fwsc
hardware/ac791n/build/Beta683_Build_Report.txt
hardware/ac791n/build/Beta683_Preflight.txt

SAFEGUARDS
The source patch requires the previously audited 979 feature markers and
compares entire native render function before/after. The Drum and Bass
renderers are inverse-checked to reject unintended non-display edits.
49 cumulative offline Python tests PASS as of packaging. Tests validate
synthetic C-source transformations, not actual JieLi compilation or on-
device LCD behaviour. The full build/preflight MUST run on your Mac.
The resulting .fwsc is a CANDIDATE ONLY until independent binary audit.
Keep Beta 6.8 FIX2C / Beta 6.7 FIX1 available for rollback.
