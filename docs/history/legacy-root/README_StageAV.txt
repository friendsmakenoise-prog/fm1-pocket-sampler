FM-1 B-BOY / STAGE AV — FM-1_799 — UNIFIED A/B/C BBX1 / SPACE RECLAMATION
=============================================================================
DO NOT FLASH THIS FIRMWARE. FM-1_793 REMAINS THE PHYSICALLY WORKING BASELINE.

WHAT THIS SOURCE UPDATE REALLY DOES
- Link ONE three-slot 76,800-byte phrase transaction engine. Retire the older
  A-only bba_slot.o and bba_bbx1.o from the active firmware link, while leaving
  their historical source files intact for reproducibility.
- Wire the same 0x10..0x15 BBX1 packet format to A=0/B=1/C=2. No need to
  reinvent USB transport. 0x16 A status and 0x17 ABC capability remain.
- Use ONE CRC validator for all 3 slots after SFC initialization (no redundant
  A-only/B/C boot implementations). Invalid audio never enables playback.
- Keep ONE active physical audio copy per phrase. No duplicate sample ROMs.
- Remove unreachable SFC write/erase/encode machine code from this locked
  review firmware. The later device writer must be separately validated.
- Do not change the synth, FX, sequencers, 27-key controls or drum sounds.
- Explicitly measure the cross-linked application size versus FM-1_798 and
  stop if the full 16 KiB application guard would be violated.

WRITES ARE STILL PHYSICALLY LOCKED
This is a source integration, NOT a live sample-swap firmware. NOR callbacks
return -1 and write_authorised is hardcoded zero. Blank-project and verified
backup authority are not implemented device-side and are hardcoded ungranted.
The new protocol can replace all 3 slots in HOST SIMULATION ONLY. The XIP/
physical flash layout is NOT hardware-boot-verified; FM-1_795 previously failed
to boot. OEM VM project writer remains disabled. Do not install until the
boot-layout/ownership/updater problem is resolved and the owner approves a
specific new firmware/recovery test.

RUN ON YOUR MAC
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageAV_FM799_UnifiedABC_SOURCE.zip
  bash scripts/run-stageav-macos.sh
  cat hardware/ac791n/build/stageav_link/StageAV_Link_Report.json hardware/ac791n/build/stageav_link/StageAV_Package_Report.json

INPUTS REQUIRED
- Existing Stage AU build source and StageAU_Link_Report.json from Mac.
- Existing FM-1_798 review image from Stage AU Mac build.
- Authenticated Beta905_FM793_Audio_Route_Review_Bundle.zip in ~/Downloads.
- The already-installed Stage AO decoder/repacker and JieLi local toolchain.

OUTPUT
hardware/ac791n/build/stageav_link/FM1_BBoy_StageAV_FM-1_799_DO_NOT_FLASH.fwsc
StageAV_Link_Report.json reports real bytes saved (or size gained), RAM and
fast RAM, link objects and code margin. Compiler/linker errors STOP the build;
there is NO device connection, no USB writes and no firmware installation.

The original AU C source has one small backward-compatible change: it owns its
CRC function rather than importing it from the historical bba_slot.o. Its
public transaction API, geometry, on-host error/commit behaviour remain the
same. The new protocol and device bridge source are separate.
