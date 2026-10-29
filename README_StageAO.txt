B-BOY EDITION | STAGE AO | FM-1_794 SAMPLE-A PACKAGED PLAYBACK
============================================================
STATUS: REVIEW ONLY. THIS IS NOT AN INSTALLABLE/APPROVED FWSC.

Based on physically proven BBX1 transport (Stages AA/AD), Stage AH shared
sample router, Stage AM storage code, and Stage AN successful JieLi link.
This stage does not redesign Companion and does not enable NOR writes.

FUNCTIONAL CHANGE:
- Compiles original Stage AN A-free application with startup Sample A
  verification using the Stage AM complete CRC32 over 76,800 u-law bytes.
- If the sample header or readback checksum is invalid, Sample A stays
  silent; Sample B and C remain embedded and unchanged.
- Packages the original Sample A into its own physically sector-aligned
  A region 0x80000..0x92FFF (header 0x80000; audio XIP at 0x80400).
- Relocates JLFS cfg_tool.bin below 0x80000; shrinks app.bin and
  app_area_head CRC spans so Sample A is outside both checksums.
- Preserves boot region, existing non-flash.bin UFW members and OEM VM
  descriptor; re-authenticates FWSC/UFW/JLFS CRCs after packaging.
- Leaves existing BBX1 receiver in receipt-only mode, no ACTIVATE.
- Locks the original experimental BBU OEM VM project write path.

PLEASE NOTE:
The existing firmware's project SAVE-to-NOR path is disabled, not preserved.
Companion RAM/Mac project backup is unchanged, but any claimed on-device
persistent project saving needs a separately owned storage design.
The new JLFS directory and decrypt-on-XIP behavior still require target
bootloader and physical read-only validation. DO NOT FLASH FM-1_794.
In particular, this stage DOES NOT enable powered-on sample swaps yet.

YOUR MAC (download Stage AO ZIP and keep the Stage AM/AN files in repo):
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAO_SampleA_PackagedPlayback_SOURCE.zip
bash scripts/run-stageao-macos.sh
cat hardware/ac791n/build/stageao_link/StageAO_Link_Report.txt hardware/ac791n/build/stageao_link/StageAO_Package_Report.json

Prerequisites:
- Beta905_FM793_Audio_Route_Review_Bundle.zip in ~/Downloads
- Stage AM slot sources, prepared sample and link source from Stage AN
- Pinned Sloop/JieLi toolchain and Docker as before.

If any step reports STOP, do not use a partial .fwsc file. Upload the
Terminal errors and StageAO_Link_Report.txt.
