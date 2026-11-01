B-BOY BETA 7.1 STAGE E — PERSISTENT SAVE ENGINE / OWNERSHIP AUDIT (OFFLINE)
============================================================================
STATUS: SOURCE ONLY; ZERO ON-DEVICE STORAGE BYTES AUTHORISED.

Why this stage is offline
-------------------------
FM-1_999 is the current hardware-tested Stage D RAM Save/Load baseline.
Earlier physical readouts showed some vendor-reserved VM reads as erased,
but no ownership grant or update/restore proof was established. DO NOT write.

This adds a portable C project-journal format/selector with no device I/O.
It models power-safe A/B records using a 256-byte final metadata page and
last-write commit marker. It deliberately does NOT connect to a flash driver.

Provisional capacity model
--------------------------
Total 16384 B; A 8192 B + B 8192 B; separate 4KiB erase sectors;
max per project 7936 B including existing BBP1 header/TLV/CRC; metadata
page at offset 7936, last 4 bytes 'DONE' commit. The Stage D RAM engine
may hold up to 8192 B — a project over 7936 B cannot be stored in this layout.
Do not truncate; refuse with a clear message. 4 saved projects would require
more proven storage; this proves only redundant *one* project first.

The 0x93000..0x97000 physical gap happens to be 16KiB but is UNOWNED and
UNMEASURED. The gap is not a storage allocation. Prior candidate inside
stock VM (0x97000..0xED000) remains BLOCKED. No hardware probe in this patch.

Four commands after downloading ZIP to Downloads
------------------------------------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta71_StageE_Persistent_Save_Safety_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta71_stageE.py' -v
bash ./scripts/run-beta71-project-stageE-macos.sh

Report: hardware/ac791n/build/Beta71_StageE_Persistence_Gate_Report.txt
Send report here. Push just project source, scripts and tests to your repo.
DO NOT FLASH, because NO FWSC is generated. Keep FM-1_999 as fallback.

What remains to unlock actual power-cycle persistence
-----------------------------------------------------
1. Prove ownership of a dedicated physical storage range independent of VM/USR,
   or audibly accept a fully audited replacement of vendor VM storage (not now).
2. Determine and verify physical block erase/program semantics, with backup,
   hardware fault/recovery plan and actual flash fingerprints.
3. Resolve post-999 installer identity with updater evidence rather than guessing.
4. Connect this journal engine to a verified write path, stage a narrow binary
   candidate and perform independent binary audit BEFORE controlled flash.

Note: firmware updates may invalidate even a dedicated project store. The
onboard project would eventually need backup/export into Companion too.
