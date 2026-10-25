# FM-1 B-Boy Edition — Stage N: project persistence engine (FM-1_785 development)

## Decision and scope

The **next flashable firmware identity is `FM-1_785`**, not `FM-1_784`: the updater refuses to install an update with the same identity. **No firmware FWSC or firmware installer is contained in this source patch.** The installed `FM-1_784` and Companion v0.14.31 remain unchanged.

This package implements the small *real C journal engine* needed for eventual standalone SAVE/LOAD. It is not a new toy Python-only journal format and does not alter the existing `BBP1` song format. It can be linked to the existing Stage D BBP1 RAM record and restore workflow **after** a specific physical flash region and native driver have been approved.

## Implemented

- Two 8 KiB copies of one project record (redundancy, **not** two independent named projects).
- 64-byte header, 7,616-byte maximum BBP1 record, 256-byte erased guard at the end of each 4 KiB sector.
- CRC32 and bank SHA-256 in storage envelope, with external full BBP1 validation callback.
- Idle/inactive slot chosen by wrap-safe project generation; generation must move forward.
- Readback for every programmed 32-byte data chunk and uncommitted header.
- Commit marker written last; interrupted operations leave the older valid copy untouched.
- On recall, checksum-invalid new copy is ignored and earlier valid copy is recoverable.
- Refuses initial creation when any byte in either candidate slot is not `FF`.
- Physical flash address is deliberately **unassigned** by default; no FM-1 read/program/erase driver is bound.
- No extra 7.6 KiB global buffer: the caller provides the existing project record storage.

## Not yet implemented / validated

- Actual FM-1 binding, flash driver, SAVE button handling, boot-time load and on-screen project menu.
- Validating native AC791N erase/program timing, IRQ, XIP, power-cut behaviour and flash wear.
- Physical ownership and retention over stock M-UPGRADE. The erased 0x93000..0x97000 range may be stock settings; 0x99000..0x9D000 belongs to the manufacturer VM. Neither is granted to the custom writer.
- Final app / RAM budget: FM-1_784 had only **420 bytes spare above the 16 KiB app reserve**. A linked writer must first regain application space; the old read-only diagnostic can be removed, and nonessential features assessed only with approval.
- Multiple independently named projects. This revision is one crash-resilient project slot with A/B redundancy.

## Four commands (Mac Terminal)

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageN_FM785_ProjectPersistence_Core_SOURCE.zip
bash ./scripts/run-stageN-project-journal-macos.sh
cat hardware/ac791n/build/StageN_Journal_Host_Test_Report.txt
```

The third command compiles the engine with the Mac's `clang` and runs **one** native test program. It checks project write/read, capacity, CRC, sample bank identity, guards, 29 interruption boundaries, 3 torn commit sequences and fail-closed behaviour. The fourth command simply displays the locally saved report. No firmware build, USB transfer, read of actual flash, firmware installation, or changes to the user's Mac projects occur.

## Integration contract for the next firmware build

1. Reserve the genuinely new identity `FM-1_785` throughout source, FWSC and update labels; do not clone a firmware while reusing the `784` identifier.
2. Replace the temporary full-flash diagnostic with the new feature, rather than adding to the already tight headroom.
3. Wire `bbn_save` after the already-working HOME short-SAVE BBP1 snapshot has been encoded, using its generation and bank SHA.
4. Wire `bbn_load` to read into the existing `bb71_record` buffer, validate BBP1/FX/bank, then use Stage D's existing *all-sections-validated-before-commit* musical-state restoration.
5. On power-on, initialise the RAM generation from the loaded project's generation. Otherwise a new post-boot snapshot could be erroneously older than the saved one.
6. **Do not set the physical base or bind erase/program callbacks until we have a legitimate writable namespace plus clear rollback and updater-retention evidence.** Empty (0xFF) means erased, not owned.
7. Test one genuine save/power-off/load workflow after link and resource checks pass. Do not multiply repetitive offline review stages.

## Known physical flash evidence

The Stage M `FM-1_784` full-flash report showed two matching 1,048,576-byte reads (SHA256 `9bacab62d5de88547ab6e5b8082084b448886edafd2e8fe4559dbe97de88c1bd`), 0/143 packaged firmware sector differences, and matching boot head. The candidate settings gap and candidate VM area currently read `FF`, but stock ownership remains unproven. Keep raw dumps offline and private.

**This is substantive production-oriented source development, NOT permission to perform an experimental flash write.**
