STAGE AY / FM-1_802 — CONTROLLED BOOT-ISOLATION AND JLFS COMPATIBILITY DIAGNOSTIC

This is an actual Stage AX-derived source/link/package update, not a flashable release.
It isolates possible A/B/C XIP/CRC causes WITHOUT changing FM-1_801 JLFS geometry.
It also proves why restoring FM-1_793 cfg position would corrupt Sample A erase ownership.

No physical flash writes, no sample swaps, no boot claims. All phrases will be
SILENT if a future, separately authorised diagnostic boot trial is attempted.
The hardware should continue running FM-1_793.

To run from the repository root (after unzipping this source ZIP):
  bash scripts/run-stageay-macos.sh

Generated reports under hardware/ac791n/build/stageay_link/:
  StageAY_Link_Report.json
  StageAY_Package_Report.json
  StageAY_Boot_Risk_Decision.json
  FM1_BBoy_StageAY_FM-1_802_BOOT_ISOLATION_DO_NOT_FLASH.fwsc

The package script REQUIRES the exact FM-1_801 candidate in:
 hardware/ac791n/build/stageax_link/FM1_BBoy_StageAX_FM-1_801_DO_NOT_FLASH.fwsc
and the geometry script the authentic FM793 ZIP in Downloads.

Current code is compiled from the existing authenticated Stage AX Mac source.
It makes no changes to historic scripts, packaged sample contents or the
known-good FM-1_793 image.

DO NOT FLASH FM-1_802. No flash authority is conferred by this ZIP.
