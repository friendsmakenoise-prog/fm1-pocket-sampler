FM-1_800 / STAGE AW — BOUNDED SAMPLE VALIDATION + READ-ONLY PROGRESS
===============================================================
Source integration and actual JieLi link on your Mac. NO DEVICE ACCESS.
DO NOT FLASH any Stage AW output. FM-1_793 is the working baseline.

Four commands (download the ZIP into ~/Downloads first):
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_StageAW_FM800_BoundedBoot_SOURCE.zip
 bash scripts/run-stageaw-macos.sh
 cat hardware/ac791n/build/stageaw_link/StageAW_Link_Report.json hardware/ac791n/build/stageaw_link/StageAW_Package_Report.json

Why Stage AW:
 Stage AV verified all 230,400 bytes of A/B/C audio in one pass during
 startup. Stage AW initializes validation state at boot and performs at most
 one 256-byte audio CRC page per foreground service iteration, only after
 SFC is ready, only outside recovery mode, and only when audio/transport
 is idle. A/B/C routing stays muted until the complete CRC is verified.

 New BBX1 opcode 0x18: READ-ONLY A/B/C validation progress. Reply index:
 bits 0..2 = verified slots A/B/C; bits 3..5 = invalid slots A/B/C.
 Reply slot = current validation slot 0..3; 3 means finished.
 Status is always BBA_R_LOCKED, NEVER an erase/transfer permission.
 Companion bboy_abc_readonly_status.py can form a future read-only query and
 validate a response; it does not open/send MIDI or erase flash.

 Host tests use the actual shared CRC and BBX1 C source, a simulated NOR
 reader, packet reply checks and a stubbed firmware service. None touch FM-1.

 The review firmware keeps exactly one sound per flash slot; no embedded
 phrase duplicates. The old manufacturer VM journal stays write-disabled.
 NOR erase/program callbacks remain hard-locked. Existing unified BBX1
 transfer/replacement C objects remain in the link; actual device writes are
 NOT enabled. No evidence that the altered JLFS/cfg partition boots properly.

 Preconditions:
 Stage AV was successfully built on this Mac. Historical Stage AV source
 and build tools are in the repo; Beta905_FM793_Audio_Route_Review_Bundle.zip
 remains in ~/Downloads and the generated JieLi source + dependencies exist.

 Expected files if JieLi compilation succeeds:
 hardware/ac791n/build/stageaw_link/StageAW_Link_Report.json
 hardware/ac791n/build/stageaw_link/StageAW_Package_Report.json
 hardware/ac791n/build/stageaw_link/FM1_BBoy_StageAW_FM-1_800_DO_NOT_FLASH.fwsc

 IMPORTANT: this mitigation addresses one concrete possible startup stall.
 It does NOT identify or cure the FM-1_795 boot failure root cause; actual
 boot behaviour, OEM memory ownership, updater preservation, and physical
 NOR programming remain unverified. Submit reports and FWSC for review.
