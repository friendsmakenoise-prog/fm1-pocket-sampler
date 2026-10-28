B-BOY STAGE AH / FM-1_793 — REVIEW-ONLY PHRASE SOURCE ROUTER & POOL FEASIBILITY

WHY
Stage AG proved sample A/B/C are inside CRC-protected, non-erase-aligned app.bin.
There is no authorised live-writable audio area on the current device. This
update takes a concrete firmware-side step toward a single-copy sample model:
replace direct sample-array indexing in one shared playback function with a
read-only 3-slot ROM address-and-length registry, preserving all sample bytes.
It also provides a tight geometry analysis of the FUTURE relinked app.

WHAT IT DOES NOT DO
No flash writes, no flash erases, no mutable/activated assets, no sample-archive
USB sender, no flash partition changes. Not hot-swapping. Do not flash the
review firmware before independent code/binary/boot audit. 16KiB reserve stays.

REQUIRES
Previously installed Stage AG source and verified FM792 Stage AF review bundle
in hardware/ac791n/build. The existing Stage AF builder/reference files and
JieLi Mac/Docker environment must be present. FM-1_791 remains on the device.

COMMANDS
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAH_ReadOnlyAudioRouter_PoolFeasibility.zip
bash scripts/run-stageAH-audio-router-macos.sh
bash scripts/build-beta905-fm793-macos.sh

If the builder finishes (possible STOP on old exact relocation gates), upload:
hardware/ac791n/build/Beta905_FM793_Audio_Route_Review_Bundle.zip

For the offline layout calculation separately:
python3 scripts/stageAH-layout-feasibility.py --bundle hardware/ac791n/build/Beta904_FM792_Voice_Dedup_Review_Bundle.zip --report hardware/ac791n/build/StageAH_Pool_Feasibility_Report.txt

Only ROM-only playback source indirection is integrated. Flash layout needs
separate boot/JLFS validation before a single-copy writing backend can exist.
