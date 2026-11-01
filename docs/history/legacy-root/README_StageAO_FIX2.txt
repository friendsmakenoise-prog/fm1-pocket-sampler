FM-1 B-BOY — STAGE AO FIX2 (RESTORE EXACT SAMPLE B/C AUDIO)
============================================================
REVIEW ONLY. DO NOT FLASH THE GENERATED FM-1_794 FWSC.

Issue found during independent inspection of Stage AO built firmware:
- Sample A is correctly separated in 0x80000..0x92FFF.
- Sample B/C were carried unchanged from the *compiler* payload instead of
  being rebanked to the sounds in the final FM-1_793 package.
- The Stage AO linker and source code did not need modification.

This corrective script:
- Refuses any unknown FM-1_794 input SHA-256 or non-pinned Beta905 reference.
- Locates the exact compiled B/C arrays by full 76,800-byte equality (not by
  unsafe absolute byte offsets) and verifies their historical whole-bank hashes.
- Restores both B/C from the independently authenticated final FM-1_793 FWSC.
- Recalculates only the app.bin / app_area_head JLFS CRC-bearing records,
  the encrypted flash.bin UFW CRC, and wrapper checksums/markers.
- Independently reparses/redecrypts the result, and verifies sample A, cfg,
  boot region and every protected outer UFW member are byte-exactly preserved.
- Does not run any firmware updater, send MIDI/USB or write to FM-1 flash.
- Creates a NEW review-only FWSC; never overwrites the original.

YOUR FOUR MAC COMMANDS (from the original repo; with Stage AO and FIX1 installed):
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAO_FIX2_BC_Restore_SOURCE.zip
python3 scripts/stageao_fix2_restore_bc.py --candidate hardware/ac791n/build/stageao_link/FM1_BBoy_StageAO_FM-1_794_SAMPLE_A_BOOT_REVIEW_ONLY.fwsc --bundle ~/Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip --out hardware/ac791n/build/stageao_link/FM1_BBoy_StageAO_FIX2_FM-1_794_REVIEW_ONLY.fwsc --report hardware/ac791n/build/stageao_link/StageAO_FIX2_BC_Integrity_Report.json
cat hardware/ac791n/build/stageao_link/StageAO_FIX2_BC_Integrity_Report.json

Expected correct review-only FWSC SHA-256:
486a496ec41599f048466fbfc6053b8337fd3b3ab6b1c5532e13552d5eb9c192

NO FLASH APPROVAL: physical bootloader behaviour, XIP playback, NOR/VM write
protection and Companion transfer-to-flash activation are NOT hardware proven.
This fix repairs audio bank integrity only, not the live sample-swap feature.
