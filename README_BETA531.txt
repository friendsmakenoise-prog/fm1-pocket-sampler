FM-1 B-BOY HARDWARE BETA 5.3.1 / MONOPHONIC FM SEQUENCER
=======================================================
Candidate uploader identity: FM-1_957.
Proven hardware baseline: Beta 5.3 / FM-1_956 (BB-01 sixteen-sound kit).

WHAT CHANGES
------------
MONO (SYNTH > ARP performance screen, K1 MODE):
- A stopped step entry or live REC / OVR / WAIT insertion writes exactly one
  FM note per step. Entering a second/different pitch on the same step
  REPLACES the previous note; its older second-note slot is cleared.
- A newly sequenced note releases all previous active sequenced note gates,
  including a previous long overlapping gate. It is the only sequenced pitch
  requested while its gate remains active.
- A held physical synth key is suppressed while a MONO sequencer note sounds.
  Once the sequencer gate releases, normal physical audition can resume.
- Switching modes during a held poly chord collapses the audible sequenced
  voices to one. The existing stored second note remains *on disk/in memory*
  for later POLY playback until you actually edit that step in MONO.
- The FM sequencer header indicates MONO 1 NOTE when appropriate.

POLY / CHORD / ARP:
- The inherited maximum two FM notes per step remains in place.
- Existing poly sidecars, gate-length adjustments, quantise, undo and FM note
  sequencing are otherwise left intact.
- Mono stored notes become permanently single-note only for the steps you
  write to; changing mode does NOT erase untouched poly steps.

UNTOUCHED
---------
- All sixteen original BB-01 drum WAVs and their exact 5.3 encoding.
- Sixteen independent drum sequencer lanes and drum UI.
- A/B/C sampler loops, eight factory FM voices, mixer, mode LEDs, LCD DMA.
- Stock flash partitions, bootloader, recovery and all flash safety checks.
- Power-off persistence is NOT added by this update.

INSTALL THE SOURCE OVER YOUR WORKING BETA 5.3 CHECKOUT
---------------------------------------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta531_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta531_*.py' -v
bash ./scripts/build-hardware-beta531-macos.sh

Run all inherited tests if desired:
python3 -m unittest discover -s tests -p 'test_beta53_*.py' -v
python3 -m unittest discover -s tests -p 'test_beta521_*.py' -v
python3 -m unittest discover -s tests -p 'test_beta52_*.py' -v

UPLOAD FOR INDEPENDENT PRE-FLASH AUDIT
--------------------------------------
hardware/ac791n/build/FM1_BBoy_Hardware_Beta531.fwsc
hardware/ac791n/build/Beta531_Build_Report.txt
hardware/ac791n/build/Beta531_Preflight.txt

DO NOT FLASH until the actual compiled firmware has passed independent review.
This source ZIP alone is not a cross-compiled, flash-ready firmware.
Retain the working FM-1_956 Beta 5.3 for rollback.

TEST AFTER FLASH (ONLY IF AUDIT CLEARS IT)
-----------------------------------------
1. Select MONO in SYNTH > ARP performance; enter two keys at one FM step.
   Expected: last note wins, no two-note chord. Use undo to check restoration.
2. Sequence a long gate followed by a new pitch. Expected: no sustained
   overlap, and no sharp click/popping from the note handoff.
3. Enter a two-note step in POLY, switch to MONO. Expected: playback single;
   switching back to POLY restores both saved pitches if untouched.
4. Test fast 1/16 and 1/32 basslines for missed notes, FM envelope tails,
   poly mode regression, REC/OVR/WAIT and MIXER FM level.
