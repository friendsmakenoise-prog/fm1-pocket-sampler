B-BOY EDITION - HARDWARE BETA 6.8 FIX1: ALL SEQ HEADER PARITY + BASS STEP 17 FIX
================================================================
SOURCE PATCH ONLY. This ZIP does NOT contain flashable firmware.

PARENT
Tested on hardware: Beta 6.7 FIX1 firmware identity FM-1_977.
Requires your existing local checkout with all Beta 6.7 FIX1 scripts, official
pinned FM-1 V15 stock .fwsc, existing JieLi compiler and protected boot path.

FOUR-LINE BUILD (Mac Terminal)
------------------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta68_FIX1_Bass_Step_Counter_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
bash ./scripts/build-hardware-beta68-macos.sh

EXPECTED FILES - UPLOAD ALL 3 FOR AUDIT BEFORE FLASH
---------------------------------------------------
hardware/ac791n/build/FM1_BBoy_Hardware_Beta68.fwsc
hardware/ac791n/build/Beta68_Build_Report.txt
hardware/ac791n/build/Beta68_Preflight.txt

CHANGE
------
- A/B/C/FM/DR native SEQ screens inherit the *working* Bass-style second
  header row BAR current/total, STEP current/total, and cyan E edit position.
- Navigation derives from each track's own 96-PPQN period and grid, so
  bar count works even with 1/8, 1/32 and triplet quantise.
- FIX1: mark both LCD header strips (0x0003) on playback and edit step change.
- FIX1: removes the Bass STEP counter freeze at 17 during playback by
  including the y=29 BAR/STEP/E display strip on EVERY playhead advance.
- Confirm STEP shows 18, 19 ... 64, returns 01 on wrap, and BAR also follows.
- 4x16 grid, BPM, run/record transport, tools, sounds and keys are unchanged.
- Bass dedicated sequencer timing/recording/note gate and sound are unchanged;
  only the shared screen-dirty mask expands to cover its second header line.
- No new FX/presets/save/transfer facilities in this UI-only increment.

LIMITATIONS & SAFETY
--------------------
Offline Python unit tests cover the step-17 boundary/mask regression and
source safety guards only. These do
NOT replace the Mac cross-compiler, independent .fwsc audit, physical LCD
inspection, or CPU/playback testing. DO NOT FLASH THE ZIP. Keep confirmed
Beta 6.7 firmware as the rollback. Build STOPs if inherited layout/markers
are ambiguous. Do not override or bypass any STOP guard.
