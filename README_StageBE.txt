STAGE BE — FM-1_804 / RESTORE ON-DEVICE SAVE & HOLD-SAVE LOAD
===========================================================

TARGET: FM-1_804, using the exact known-booting FM793 JLFS partition layout,
with all Stage AZ FM803 A/B/C USB receipt + musical functionality preserved.

WHAT THIS DOES
- Reconnects the previously working BBP1/BBP2 SAVE/LOAD functions to a
  write-capable dual 8-KiB A/B project journal with power-fail recovery.
- Relocates the project journal from the unsafe old A0000..A3FFF sample region
  to 97000..9AFFF, the original Sloop PROJECT0/PROJECT1 region (four sectors).
- Exactly two source includes differ from the FM803 source transform. The full
  old UI, audio engine, drums, sequencer, synth, bass, FX and BBX1 A/B/C CRC
  receipt code remain unchanged.
- Retains exact FM793/803 playable A/B/C embedded sound bytes and the SAME
  JLFS/UFW app, cfg and boot geometry. Does NOT repartition OEM VM.
- Refuses unknown/foreign storage content rather than erasing blindly.

EXPLICIT OWNER TRADE-OFF
You approved deletion of existing test projects. PROJECT0/PROJECT1 Sloop
storage 97000..9AFFF is repurposed for the B-Boy journal. Stock Sloop project
slots 0 and 1 should not be used with B-Boy persistence. This source does not
silently erase unknown/foreign objects: a nonblank foreign Sloop object will
cause FLASH FAILED, requiring a deliberate recovery/format decision later.
It NEVER erases sample storage at A0000, OTA, factory settings or other slots.

COMPANION PRESERVATION
A new, separate Companion 0.14.41 clone supports both FM803 and FM804 for
A/B/C receipt, verified project backup and verified RAM restore. It requires
an existing authentic Companion 0.14.40 app. The original apps are untouched.
FM804 backup archives carry the source-device identity FM804 while explicitly
labelling the embedded FM803 image as factory-sound REFERENCE, not the running
FM804 firmware. This does NOT make NOR project save happen via USB restore.

MAC — FOUR COMMANDS (ZIP IN ~/Downloads)
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageBE_FM804_SaveRestore_SOURCE.zip
bash scripts/run-stagebe-macos.sh
python3 scripts/install-companion-fm804-v1441.py --install

AFTER BUILD: Upload these THREE generated files for independent binary audit:
(You may use Finder to select them; no extra terminal command required.)
  hardware/ac791n/build/stagebe_link/FM1_BBoy_StageBE_FM-1_804_SAVE_REVIEW_ONLY.fwsc
  hardware/ac791n/build/stagebe_link/StageBE_Link_Report.json
  hardware/ac791n/build/stagebe_link/StageBE_Package_Report.json

THIS ZIP DOES NOT INCLUDE A LINKED .fwsc AND DOES NOT FLASH THE DEVICE.
The JieLi cross compiler and the pinned repo dependencies are expected on
YOUR MAC, not in the current hosted environment. A successful host test is not
proof of boot or successful NOR operation. Do not flash until binary reviewed.

FIRST PHYSICAL TRIAL (ONLY AFTER LINK AND AUDIT)
1. Keep verified Companion .bboybackup and FM-1_793 recovery firmware on Mac.
2. Flash approved FM-1_804 with the proven Mac recovery procedure.
3. Build a tiny beat, HOME tap SAVE once; verify UI says SAVED, not FLASH FAILED.
4. Power off/on; HOME hold SAVE; verify the beat, tempo, drum steps and FX.
5. Quickly audition A/B/C, bass, synth and drums. No need to repeat 7,200 USB
   packets: BBX1 implementation remains byte-for-byte unchanged.

NEXT FEATURE MILESTONES
Stage BF: actual persistent A/B/C audio storage and activation without moving
        app/cfg/boot regions; transfer-to-C RC proof followed by exact readback.
Stage BG: one-shot drum pad sound replacement preserving pad notes/steps.
Stage BH: DX7 50-voice and bass patch bank sound replacement.
No hot-swap is enabled by this Stage BE bundle.
