FM-1_788 Stage U, FIX 1 — inherited source write gate

Problem: build_beta721_musical_sync.py requires the original OTA-only FL_RANGE_OK write gate. Stage U expanded it prematurely even though the sector backend is runtime-locked.

Fix: Leave original 0xE0000..0xE5000 HAL write permission untouched, link sector journal + hardware adapter with bbu_write_enabled permanently 0, and require the legacy OTA-only gate in both Stage U patch and linked source checks. Runtime adapter read path remains available for size/integration validation; ERASE/PROGRAM for project sectors have no HAL permission in this review build. No flash writes are authorised.

Local tests: one reversible exact-source patch; refuses widened gate and modified updater wrapper; compile-time write lock; no device IO. This tests the actual pinned FM-1_785 source fixture, not a dummy sample. The native host tests are unchanged.

Run from repo:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageU_FM788_OTA_WriteGate_FIX1.zip
  bash ./scripts/run-stageU-fm788-macos.sh
  bash ./scripts/build-beta900-fm788-macos.sh

If build succeeds upload hardware/ac791n/build/Beta900_FM788_Sector_Journal_Review_Bundle.zip and StageU_Proposed_Sectors_ReadOnly_Audit.txt. Do not flash this review firmware.
