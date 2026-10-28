# FM-1 B-Boy Stage U — FM-1_788 A/B sector persistence integration (REVIEW ONLY)

## What changed

- Stage T BBP2 project and BBP1 Companion compatibility stay intact.
- A real two-copy flash journal is now compiled in source: two 8192-byte slots,
  in four 4096-byte sectors at `0xA0000..0xA4000` (proposed, NOT authorised).
- Each copy contains complete BBP1/BBP2 project up to 7616 bytes, legacy bank ID,
  actual A/B/C bank SHA, per-record CRC32 and generation.
- An erased target is only selected after *both* slots are scanned; foreign
  occupied data cause STOP, and a completed older copy is never erased on a
  new SAVE. Payload readback is verified before commit marker is programmed.
- Uses the **pinned GPL-3-only SLOOP FM-1 HAL** `fm1_flash.h`: RAM-resident erase
  and program functions, same JEDEC test as the working firmware, strict
  project-specific address gates. OTA wrapper calls still enforce their original
  OTA-only 0xE0000..0xE5000 window; the HAL check also recognises the
  proposed four-sector 0xA0000..0xA4000 project window, but the physical
  project write-enable remains fixed to zero. Boot/OTA payloads unchanged.
- Reuses the existing 8192-byte project buffer, no separate 8K staging buffer.
- Physical writes are DISABLED. `bbu_write_enabled=0`, `BBU_ENABLE_FLASH_WRITES=0`,
  compile-time error for enabling review mode, no runtime setter. The actual
  read/erase/write paths are linked for resource measurement but cannot write.

## What needs proving before activation

1. Final FM-1_788 link passes *full* JieLi RAM, fast-code, 16KiB free reserve,
   sample-bank, boot and OTA checks, followed by an independent firmware audit.
2. The four candidate 0xA0000–0xA4000 sectors remain blank in the verified
   live unit and are explicitly allocated to B-Boy. The Stage M historical
   backup's blank state **is insufficient proof of ownership**.
3. Physical interrupted erase/write and updater-retention tests must be
   agreed, with full device backup and functioning recovery procedure.
4. Storage status needs distinct SAVED/STORE LOCKED/STORE ERROR UI feedback,
   and BBP2 restored across reboot. Per-bank compatibility is currently
   conservative: it refuses a changed actual bank.
5. Companion must allow FM-1_788 before RAM project sync on that firmware.

## Test and build

1. `cd ~/Documents/GitHub/fm1-pocket-sampler`
2. `unzip -o ~/Downloads/FM1_BBoy_StageU_FM788_SectorJournal_SOURCE.zip`
3. `bash ./scripts/run-stageU-fm788-macos.sh`
4. `bash ./scripts/build-beta900-fm788-macos.sh`

Upload `hardware/ac791n/build/Beta900_FM788_Sector_Journal_Review_Bundle.zip`
and `hardware/ac791n/build/StageU_Proposed_Sectors_ReadOnly_Audit.txt`.

**No install / no write approval** follows from a successful build.
