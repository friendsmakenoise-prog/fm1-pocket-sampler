# FM-1 B-Boy flash ownership and restore gates (design-only)

**Evidence:** physical read reports from 2026-10-13 found all 240 KiB candidate
bytes erased before and after the observed FM-1 firmware update; positive
control reads matched known programmed firmware locations. Source of truth:
`evidence/Beta698_Full_960_Pages.txt`, `evidence/Beta700_After_Upgrade_960_Pages.txt`,
`evidence/Beta699_Physical_Read_Control.txt`, and the retention assessment.

**Unknown:** stock V15 reserves the candidate region as VM, so B-Boy cannot
claim storage ownership from erased contents. All future bootloader, OTA,
rollback and manufacturer recovery update paths must be considered; a single
non-destructive update does not prove all future upgrades preserve data.

**Write-blocked tasks to tackle before any trial:**

1. Map all VM users, stock settings, firmware update and recovery operations
   from confirmed stock SDK/loader evidence, not solely third-party SLOOP.
2. Establish a recovery/backup contract (including returning to manufacturer
   firmware and restoring the previous B-Boy firmware without losing projects).
3. Simulate an append/copy-on-write sector allocator and alternate 4 KiB
   catalog sectors in the desktop tests; recover after interruption at **every**
   data/metadata/erase boundary. Two metadata sectors are an assumption only.
4. Validate write driver, chip identity, page boundaries, sector erase,
   timing, checksums, endurance and read-after-write in source and linked
   firmware *without enabling writes on the installed device*.
5. Independent binary audit and explicit risk approval before any separately
   designed, minimal physical hardware-write trial. Keep rollback and external
   backups ready; preserve manufacturer regions.

**Now:** app only shows theoretical initial fit and replacement-sector
headroom. Actual persistent writable capacity is **0 bytes authorised**.
