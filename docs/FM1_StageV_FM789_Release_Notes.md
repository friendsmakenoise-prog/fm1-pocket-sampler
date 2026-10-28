# Stage V / FM-1_789: Experimental power-off project storage candidate

This changes **real hardware behaviour** relative to Stage U. **Do not flash the output ZIP directly.** Upload its review bundle for an independent compiled firmware audit and explicitly accept the risks of reusing manufacturer-VM sectors before any hardware test.

## What is wired

- HOME tap SAVE: freshly capture BBP1 musical state, compact with BBP2 when useful, store through the two-copy journal. Only display **FLASH SAVED** after the write returns and journal readback validates. A failed save displays **FLASH FAILED** while retaining a valid RAM snapshot.
- HOME hold SAVE: restore RAM record if it exists; after a power-cycle load the newest valid on-device journal copy, reconstruct BBP1, validate all sections, and restore musical state. Display **FLASH LOADED** on successful nonvolatile recall.
- Read-only journal generation check before each new SAVE prevents stale-generation failures when a new beat is created immediately after boot without loading the previous one.
- OTA-only original SLOOP `FL_RANGE_OK` and `ota_erase`/`ota_prog` checks remain unchanged. Two *separate* RAM-resident NOR helpers use the precise interval `0xA0000..0xA4000` and enforce alignment/flash-page bounds.
- Each 8 KiB copy erases its inactive 2 sectors, writes data, read-verifies, and commits last. No heap or extra 7616-byte RAM snapshot buffer.
- Project snapshots still refer to the existing ROM A/B/C samples and selected 50 FM presets; audio samples are not included. The historical sample-bank hash remains the compatibility identifier.

## Critical limitations

The target sectors are inside OEM JLFS `VM` (`0x93000..0xE9000`), **not B-Boy-owned simply because they were erased in two snapshots**. The custom firmware currently does not call `syscfg`/manufacturer VM functions, but no full proof of OEM/bootloader/updater future collision or retention exists. Installing this firmware and saving may affect factory settings or future update behaviour. **Do not revert to stock firmware with unbacked-up projects.** A read-only audit is not proof of future write safety. Power-loss and endurance behaviour have been host-simulated, not verified on physical hardware.

Before any hardware test, ensure the previously captured raw full-flash backups remain stored off-device, existing `.bboyproj` projects are backed up through Companion, and the final FWSC compiled on the Mac passes separate inspection. In initial test, stop transport and audio, perform one small project SAVE, power-cycle, hold SAVE, then verify a second SAVE. If a failure occurs, do not repeatedly erase; recover through the known good FM-1_785 image.

## Host tests and build

The Stage V host mock exercises the real adapter with memory-backed NOR (two copies, generations, bounds and audio-idle lock) under Clang and ASAN/UBSAN; Stage U journal tests cover failure recovery and 7616-byte records. The Mac build reuses original pinned stock, 998 and 999 firmware references. The next output is review-only `hardware/ac791n/build/Beta901_FM789_Sector_Journal_Review_Bundle.zip`.

No scripts install, modify or interact with the device; scripts only read existing backups, compile test programs and construct a candidate `.fwsc` for audit.
