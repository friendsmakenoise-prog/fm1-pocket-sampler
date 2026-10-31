STAGE BD — Project Persistence Preservation + Safe Relocation

You reported working SAVE / power-cycle / hold SAVE on FM-1_793.
FM-1_803 stopped saving because it locked a flash adapter addressing the Sloop
user-sample area. This source bundle implements a host-tested replacement
journal at the native project storage area, with a fixed foreign-slot erase bug,
and runs a read-only inventory of your two full-flash backup files.

NO FLASHABLE FIRMWARE IS PRODUCED. NO DEVICE READ/WRITE/ERASE IS INITIATED.
This is not yet restoration of on-device persistence. Re-enabling persistent
SAVE requires current sector ownership evidence and a separate owner-approved
build; the existing Sloop project0/1 data cannot be overwritten silently.

Mac commands:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageBD_Persistence_Preservation_SOURCE.zip
bash scripts/run-stagebd-macos.sh
cat hardware/ac791n/build/stagebd/StageBD_Feature_Preservation_Report.json hardware/ac791n/build/stagebd/StageBD_Storage_Inventory.json

Send the two reports. The read-only scanner reads the existing 1MiB backup
pair at ~/Documents/FM1 B-Boy/Full Flash Backup/flash-read-1.bin and -2.bin.
The scan does not certify those dumps are current; before touching flash,
we must obtain fresh full readback with no destructive operation.
