STAGE BF / SINGLE-COPY A/B/C STORAGE — HOST + MAC LINK PROOF
==============================================================

IMPORTANT: DO NOT FLASH THE OUTPUT. IT IS AN APPLICATION-ONLY LINK EXPERIMENT.
NO FWSC/UFw IS GENERATED. NO MIDI/USB TRANSFER OR DEVICE FLASH WRITE OCCURS.

This package preserves working FM-1_804 SAVE/LOAD code and the existing USB
A/B/C receipt service while replacing the THREE original embedded audio arrays
with XIP pointers to three 19-sector sample slots. It is NOT yet a device
firmware: NOR read/plain-XIP boot behavior, asset provisioning and the physical
BBX1 write/ACTIVATE path remain unverified/unimplemented.

It includes a C transaction engine that supports repeated one-copy replacement
with CRC/commit-last, actual-readback stream, destructive-swap confirmation
parameters and interrupted-upload detection. Host simulator verifies NOR 1->0
programming rules, segment isolation and the four reserved SAVE sectors.
This engine is NOT included in a linked hardware send path yet.

Storage map (all values flash offsets):
  0x97000..0x9AFFF  FM-1_804 project SAVE journal — unchanged
  0xA0000..0xB2FFF  Sample A 76,800-byte u-law at +0x400
  0xB3000..0xC5FFF  Sample B 76,800-byte u-law at +0x400
  0xC6000..0xD8FFF  Sample C 76,800-byte u-law at +0x400
  0xD9000..0xDBFFF  reserved for follow-up / NOT written

This is ONE active sound per sample slot with no old sound retained in the
firmware's app image. A power failure during write invalidates only the target
sound; Companion can reinstall it once the on-device protocol is enabled.
The existing manufacturer descriptors and reserved OTA/VM fields are NOT
repartitioned. The expected per-sample cap remains 5.33 s (14,400 samples/s),
prior to future variable-length shared-pool allocation.

Mac Terminal (repo as in earlier stages):
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageBF_OneCopyABC_LINK_ONLY_SOURCE.zip
  bash scripts/run-stagebf-macos.sh
  python3 scripts/stagebf_factory_library.py

On success, Mac makes:
 - hardware/ac791n/build/stagebf_onecopy/StageBF_Link_Report.json
 - hardware/ac791n/build/stagebf_onecopy/FM1_805_LINK_ONLY_DO_NOT_FLASH_APP.bin
 - ~/Documents/FM1 B-Boy/Sound Library/Factory ABC StageBF/{A,B,C}.ulaw
 - ~/Documents/FM1 B-Boy/Sound Library/Factory ABC StageBF/ABC_ONECOPY_PROVISIONING_FIXTURE.img

The .img is a desktop-only provisioning fixture, NOT a firmware package or
flash image. Keep working FM-1_804 INSTALLED until the future on-device NOR
adapter, USB readback/activation protocol and initial sound provisioning path
have independently passed and the Mac linked image has been audited.

Please upload StageBF_Link_Report.json only (if it succeeds), or the error.
No need for further hardware tests yet. Your previously confirmed SAVE/LOAD
and USB receipt results remain accepted; no redundant 7,200-packet testing.
