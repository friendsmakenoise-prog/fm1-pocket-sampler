STAGE AX / FM-1_801 — BOOT QUARANTINE + EXACT JLFS LAYOUT COMPARISON
===================================================================
BUILD STATUS: SOURCE PATCH HOST TESTED / JIELI MAC LINK REQUIRED
FIRMWARE STATUS: REVIEW ONLY, DO NOT FLASH

CHANGE:
- The known-good startup and physical recovery-key check still run first.
- No sample audio XIP CRC checking is permitted until 5 seconds have elapsed
  after the normal splash routine, then up to 256 bytes per idle foreground pass.
- All three samples remain inaccessible until validated.
- One A/B/C BBX1 receiver/one transaction engine retained; all NOR erase/program
  methods fail and write_authorised stays zero at compile and runtime.
- The source transform and Mac build demand the exact FM-1_800 linked parent
  hash, preserve the existing 16-KiB reserve and RAM bounds, and package an
  FM-1_801 *review-only* image.
- New StageAX_Boot_Layout_Comparison.json uses the authenticated FM-1_793
  reference and actual Mac FM-1_801 package to compare JLFS rows, config
  payload, CRCs, boot bytes, VM descriptor and other UFW files. No device I/O.

RISK / IMPORTANT:
This does NOT establish why FM-1_795 failed to boot. FM-1_801 retains the
unproven layout (relocated cfg_tool.bin and shortened app_area_head). The
quarantine addresses only early sample-flash reads. NEVER install this image
based solely on a PASS build or report; retain physically working FM-1_793.
The next step after these reports is to agree a controlled physical boot trial
with verified recovery resources, not to enable live NOR writes yet.

DEPENDENCIES: All prior Stage AW/AU/AV/AM/793 files already installed in repo,
and Beta905_FM793_Audio_Route_Review_Bundle.zip in ~/Downloads.

FOUR MAC TERMINAL COMMANDS:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAX_FM801_BootQuarantine_SOURCE.zip
bash scripts/run-stageax-macos.sh
cat hardware/ac791n/build/stageax_link/StageAX_Link_Report.json hardware/ac791n/build/stageax_link/StageAX_Package_Report.json hardware/ac791n/build/stageax_link/StageAX_Boot_Layout_Comparison.json

UPLOAD THE THREE JSON REPORTS AND FM1_BBoy_StageAX_FM-1_801_DO_NOT_FLASH.fwsc
NO PHYSICAL FLASHING / NO HARDWARE WRITE PERMISSION.
