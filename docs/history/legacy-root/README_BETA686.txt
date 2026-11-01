FM-1 B-BOY BETA 6.8.6 (FM-1_983) - TWO INDEPENDENT SHARED LFOs
===============================================================
PARENT: Beta6.8.5 / FM-1_982 (independent binary audit passed; physical
        click/count-in repaint still requires user confirmation).
HARDWARE-PROVEN RECOVERY: Beta6.8.3 / FM-1_980 - DO NOT OVERWRITE.

THE PILOT
---------
* Physical LFO button is matrix key 5 (the original FM-1 top-row LFO key).
* Press once: LFO EDIT; twice: LFO ROUTING; three times: prior working page.
  HOME closes the overlay and goes Home. PLAY keeps the shared transport.
* ALGORITHM selects LFO A or LFO B independently on either page.
* EDIT: PRESETS = shape (sine, triangle, saw, square, random held),
        K1 = 1/1..1/32 + triplet tempo-sync rate, K2 = depth 0..100.
* ROUTE: K1 = FM Synth bus volume send -100..+100, K2 = Bass bus
         volume send -100..+100. Each LFO has its own send values.
* Modulation is applied on the FM and Bass mix buses only; drum/sample/click
  output paths, the actual 6-operator oscillator code and notes are unchanged.
* LFO frequency uses the global BPM. Independent phase per LFO. The C code
  performs BPM-to-phase divisions only in normal_loop (foreground), not
  during the time-critical audio block; gain changes are softly smoothed.
* All sends AND depths default to zero; no intentional audible change until
  a user creates a routing.
* LFO key LED indicates that its page overlay is open. Existing LED scanner,
  audio DMA, bootloader, recovery, sequencer, sample assets are unchanged.

IMPORTANT SCOPE LIMITS
----------------------
This is a deliberate, limited FIRST modulation implementation. The ROUTE page
states 'CUTOFF: AFTER FILTER FX' because neither FM nor Bass currently has
an independently controllable synth-style cutoff filter. We will add
independently benchmarked cutoff destinations subsequently, then consider FM
timbre/pitch, sample/FX destinations, and rate/free-run options. This avoids
shipping an attractive but nonfunctional parameter.

No 50-Bass-preset bank, attack-click fix, recording/storage or FX engine.

OFFLINE VALIDATION PERFORMED HERE
--------------------------------
- 86 inherited and new source-regression tests PASS on synthetic fixtures.
- Host C compile of 2-LFO DSP core PASS (-std=c11 -Wall -Wextra -Werror).
- Host numeric smoke test: sine modulation spans both sides of unity gain;
  depth=0 returns target gain to 32768; rate increments are nonzero.
- Actual generated firmware source is NOT locally built and is not claimable
  as hardware validated until run through your Mac JieLi build.

MAC COMMANDS
------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta686_Dual_LFO_Stage1_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
bash ./scripts/build-hardware-beta686-macos.sh

OUTPUTS TO SEND FOR INDEPENDENT AUDIT BEFORE FLASH
-------------------------------------------------
hardware/ac791n/build/FM1_BBoy_Hardware_Beta686.fwsc
hardware/ac791n/build/Beta686_Build_Report.txt
hardware/ac791n/build/Beta686_Preflight.txt

CANDIDATE ONLY. DO NOT FLASH WITHOUT REPORT+PREFLIGHT+FWSC AUDIT.

FIRST HARDWARE TEST AFTER AUDIT
-------------------------------
1) LFO cycles EDIT -> ROUTE -> previous page from Synth, Bass, and SEQ.
2) LFO A SINE 1/8 depth ~40; route FM VOL +50 (Bass VOL 0). FM tremolo only.
3) Route Bass VOL +50 (FM VOL 0). Bass tremolo only.
4) Route FM and Bass together, reverse one send to -50, compare phase.
5) Switch to LFO B; set 1/16 rate and route independently.
6) Turn both depths to 0: FM and Bass outputs should return unchanged.
7) Play full 6-voice FM, Bass, three samples and drum + click: check CPU/audio
   stability, output clipping and LCD response. Keep FM-1_980 rollback ready.
