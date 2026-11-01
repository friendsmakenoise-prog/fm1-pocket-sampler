STAGE T — FM-1_787 Compact BBP2 Firmware Link — REVIEW ONLY

Changes relative to FM-1_785:
- Replaces the Stage P review-only raw NOR journal with real Stage S compact SAVE/LOAD integration.
- For future authorised persistence, BBP2 compact records can use existing project buffer and Stage D scratch arrays; BBP1 USB/Companion stays unchanged.
- No VM keys allocated; no NOR reads/writes/erases; power-off persistence NOT AVAILABLE.
- Exact FM-1_785 firmware and source SHA pins retained. 16 KiB protected app reserve, RAM and boot validation retained.
- New firmware identity FM-1_787; DO NOT FLASH before independent audit.

Four Mac commands:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageT_FM787_Compact_Firmware_SOURCE.zip
  bash ./scripts/run-stageT-bbp2-macos.sh
  bash ./scripts/build-beta899-fm787-macos.sh

If build succeeds upload hardware/ac791n/build/Beta899_FM787_Compact_Link_Review_Bundle.zip.
If it stops, paste the FIRST STOP and the last traceback. Do not install firmware.
