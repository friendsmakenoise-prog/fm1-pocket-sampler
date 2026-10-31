# Stage BE FM-1_804: full feature preservation with restored persistent SAVE

## Evidence and decisions

The user physically tested FM-1_793 **HOME SAVE → power cycle → HOLD SAVE**, and confirmed all A/B/C BBX1 2,400-packet hardware CRC receipts on FM-1_803. Their Stage BB backup also contains a valid 8-section musical snapshot. FM-1_803 is the known booting and playable baseline.

**Repository review (GitHub):** `hardware/ac791n/project/bbu_sector_journal.c/h`, `bbu_flash_adapter.c`, `bbt_persistence_bridge.c`, and Stage AZ `stageaz_bbu_flash_locked.c`. FM793 stored BBP1 or compact BBP2 by two 8KiB A/B journals at `0xA0000..0xA3FFF` and Stage AZ intentionally disabled write callbacks. The pinned Sloop `firmware/src/storage.c` identifies `0x97000..0x9EFFF` as four native project slots and `0xA0000..0xDBFFF` as sample storage. The device owner expressly authorised discarding *test project* data and requested minimal redundant testing.

**Supplied Stage BD reports:** twin full flash historical dumps matched SHA-256 `9bacab62d5de88547ab6e5b8082084b448886edafd2e8fe4559dbe97de88c1bd`; four project candidates `0x97000..0x9AFFF` all FF as of the readbacks. These are **historical**, not current flash occupancy evidence. We don't demand a new project inventory because test projects may be discarded. The code nevertheless refuses unknown/foreign data; it never guesses sector ownership from an empty historic dump.

## Exact changed source (against the FM803 Stage AZ transform)

Only the following INCLUDE locations in the 2MB generated C source differ:

```diff
-#include "bbu_sector_journal.c"
+#include "stagebe_project_journal.c"
-#include "stageaz_bbu_flash_locked.c"
+#include "stagebe_bbu_flash_adapter.c"
```

The Stage AZ BBX1 service, BBP1 USB protocol, graphical layout, musical engine, FLASH LOAD gesture, compact section encoder, BANK SHA pin, boot/recovery and main loop are unchanged. Native test compares whole transformed source after undoing only the two substitutions, byte-for-byte.

## Project journal ownership and constraints

`0x97000..0x9AFFF`: four 4KiB sectors previously allocated for Sloop project0/1; B-Boy now uses them as two 8KiB copies, committing a CRC-authenticated header **last**. Only one noncurrent slot is erased per SAVE; an interrupted erase or write leaves the prior committed project. Guard independently implemented in journal, callback, and XIP-disabled RAM SPI driver. First boot: no write until HOME tap SAVE. Load: HOME hold SAVE reads newest authenticated project with full musical Stage D field validation. No automatic SAVE/LOAD, no flash on boot, and no sample activation.

The journal uses the existing Stage BD strict foreign-data policy. It refuses unknown sectors (including original Sloop project data). Discarding user test projects is authorised but automatic blind erasure of unexpected/foreign data is **not** needed to provide safe first-save behavior when the region is blank; if detected on the physical unit, fix explicitly rather than broadening the erase window.

## Binary acceptance gates

- **Exact FM793 verified source/image SHA**; StageAZ USB receiver service and C core pinned and unchanged.
- Source transform differs from FM803 StageAZ in exactly the two project-storage includes.
- Real JieLi compile + link: app ≤ original `581564 - 16384`, RAM ≤ 98,304, fast RAM ≤ 24,576. No fallbacks to synthetic ELF.
- Linked `STAGEAZ803-ABC-REHEARSAL` and `STAGEBE804-PROJECT0_1-SAVE-97000-9B000` markers **exactly once**; old writer or Stage AZ lock marker absent.
- Packaging demands identical JLFS app and VM descriptors, cfg at `0x920DC`, original bootloader and other UFW items bit-exact, original A/B/C physically played audio streams each once, valid wrapper/flash CRCs and `FM-1_804` identity.
- The script **never flashes**. Firmware is `REVIEW_ONLY` until independent audit and hardware owner trial.

## Remaining risks and expected behavior

FM-1_804 has not been compiled on the JieLi Mac cross toolchain or flashed on hardware in this environment. A valid package cannot prove physical SPI program/erase timing. Sloop project slots 0/1 will no longer be available to Sloop while used by B-Boy. Legacy B-Boy test projects saved at A0000 will not be imported automatically by HOLD SAVE; user has allowed them to be discarded. If flash is not blank and belongs to another project format, SAVE **fails closed**. A fallback through the known-good FM803 and Companion backup remains available.

Hot-swapping is not yet implemented: FM803/804 USB BBX1 receivers verify CRC and packet count **without storing sample bytes**. A later build must make explicit sound storage ownership, readback and activation work while preserving this geometry and persistence.

## Companion regression prevention / v0.14.41

New firmware identity `FM-1_804` would otherwise be rejected by Companion 0.14.40's exact-ID handlers. The bundled separate-app installer pins exact 0.14.40 sources, modifies only Crate, USB A/B/C receipt, read-only backup, verified restore and restore UI, and preserves 0.14.40. Both `FM-1_803` and `FM-1_804` are accepted **only** on the same authenticated Stage AZ firmware protocol and matching original bank. Archive verification still pins the exact FM803 original sound image; new archives from FM804 have an explicit `source_device_identity` and distinguish the embedded sound reference from running firmware. The historical FM803 backup format, including the user's existing `test1.bboybackup`, remains readable.

The old Projects / Sync legacy buttons are unchanged and retain their established firmware restrictions. The existing explicit verified backup and restore panels handle FM804. All FM804 software compatibility remains host-tested, not yet proven against a flashed device.
