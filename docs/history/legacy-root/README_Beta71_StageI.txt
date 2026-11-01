FM-1 B-BOY BETA 7.1 — STAGE I (OFFLINE DESIGN ONLY)
===================================================
This patch does NOT build any firmware and CANNOT modify or erase the FM-1.

Replaces Stage E's prospective JOURNAL DESIGN with a new separate v2 journal
module (original Stage E module is intentionally left intact). Existing Stage
D RAM save/restore remains untouched. Never link this prototype to device
hardware or widen FL_RANGE_OK from this patch.

Why revise:
 - The Stage H report compared an 8192B capacity BUFFER to 7936B journal;
   Stage D's actual maximum encoded record from matching host definitions is
   7473B, because its drum events are bounded at 512 and other sections fixed.
 - SLOOP's update loader scans 256B sector-end pages for update records. The
   old metadata was placed on scanned pages. The new design leaves the full
   256B tail of EVERY sector erased, and moves the 64B header to slot start.
 - This yields 7616B of record capacity and 143B margin for pinned Stage D.

Proposed *unowned* addresses only:
 A 0x93000..0x95000: header 0x93000..0x9303F; payload
    0x93040..0x93EFF + 0x94000..0x94EFF; guards
    0x93F00..0x93FFF and 0x94F00..0x94FFF.
 B 0x95000..0x97000, identical local offsets.

The source and host tests are strictly offline. Host NOR simulation checks
power-loss cases. It is NOT evidence the stock updater preserves these
addresses or that M-VAVE assigns them to third-party project storage.

Four commands:
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_Beta71_StageI_Redesigned_Journal_Source_Patch.zip
 python3 -m unittest discover -s tests -p 'test_beta71_stageI.py' -v
 bash ./scripts/run-beta71-stageI-macos.sh

Upload hardware/ac791n/build/Beta71_StageI_Redesigned_Journal_Report.txt.
Do not flash/write/erase. Next meaningful investigation remains the official
loader's physical erase and update-record behaviour. FM-1_750 stays baseline.
