B-BOY EDITION -- BETA 6.3.1 -- DRUM PAD LEVEL + HOME BATTERY POSITION
=====================================================================
STATUS: SOURCE PATCH ONLY. DO NOT FLASH BEFORE INDEPENDENT FIRMWARE AUDIT.
Device identity target: FM-1_970
Parent: hardware-tested Beta 6.3, FM-1_969

WHAT CHANGES
------------
1. DRUM SEQUENCER: K4 changes the selected drum pad's LEVEL, 0-100%.
   The label now reads LVL and the bottom row reads K4 LVL.
   Level applies to manual audition AND sequenced hits and to all sixteen
   sounds individually. Default 100% for every pad; 0% mutes that sound.
   A knob detent changes level by 2%; other pads remain untouched.
   Recorded per-hit VELOCITY still works internally; the global per-hit entry
   velocity remains at its prior value but K4 no longer changes it on DR SEQ.
   LEVELS DO NOT PERSIST ACROSS POWER CYCLES. Save/project persistence comes
   later in the planned file-saving phase.

2. HOME SCREEN: Move three-step BATTERY voltage gauge from top title area to
   bottom right. This preserves space for a future BASS/Home redesign.
   Values are approximate battery voltage bands, NOT percentage or USB
   charging state.

3. LED FLICKER: NOT CLAIMED FIXED. Beta6.3 bounded foreground LED duty pilot
   is UNCHANGED. User confirmed continued flicker even at idle and on SEQ.
   A true scan-timer/interrupt migration must be designed and hardware-tested
   as an isolated experiment, with input matrix and audio scheduling review.
   THIS PATCH DOES NOT MODIFY OR ENABLE INTERRUPTS.

INHERITED/UNCHANGED
-------------------
Six FM voices, existing high-root chords/ARP, octave snapshots, 16 drum
samples, separate recorded drum event velocities, GLO HALF/DOUBLE/CLEAR PAD
/CLEAR KIT, global A/B/C/FM/DR mixer, startup/recovery, battery ADC polling,
foreground LED scanner, all existing DSP and source/bank protection gates.

INSTALL SOURCE OVERLAY ON MAC
-----------------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta631_Pad_Level_Battery_Move_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta631*.py' -v
bash ./scripts/build-hardware-beta631-macos.sh

UPLOAD THESE THREE FILES BEFORE FLASHING:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta631.fwsc
  hardware/ac791n/build/Beta631_Build_Report.txt
  hardware/ac791n/build/Beta631_Preflight.txt

NO STOCK FIRMWARE, BOOTLOADER, SDK OR COMPILER INCLUDED.
Expected official reference stock V15 source and pinned JieLi toolchain on Mac.
This is a source overlay only. Keep the proven Beta6.3 or Beta6.2 for rollback.

SUGGESTED HARDWARE CHECK AFTER APPROVAL
---------------------------------------
* Kick + snare running: select kick, reduce K4 LVL to 50 and confirm snare
  unchanged; press kick manually and check the audition level changes too.
* Select snare and try 0%, then back to 100%; check no stuck samples or pops.
* Play 6-voice FM chord over 16 drums, inspect FMUS/HPEK for regressions.
* Check battery icon lower right and no text overlap.
* LEDs are expected STILL TO FLICKER. Do not judge this as an LED fix.
