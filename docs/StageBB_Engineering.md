# Stage BB — project backup milestone

## Why this is possible without a device flash

The boot-proved FM-1_803 still includes the original BB72 project RAM GET
protocol (0x10 INFO / 0x11 READ). HOME SAVE invokes `bb71_take_snapshot`,
which writes a full eight-section BBP1 record to volatile RAM, **then** its
legacy flash save reports `FLASH FAILED` because OEM flash writes are locked.
The record may still be available for the read-only USB project service.
No Stage BB component assumes RAM is good merely because SAVE was pressed.

## Freshness and integrity gates

1. Probe exact device identity `FM-1_803` before making any BB72 request.
2. ARM reads any existing project and captures `generation` (or zero if empty).
3. The user captures a new RAM snapshot by tapping HOME SAVE.
4. FINISH reads the new record with BB72 INFO + READ, checks CRC32, format,
   section count and order, 78-byte mixer/FX payload, ARP layout and bank ID.
5. If the new generation does not exceed the armed generation, STOP.
6. Build archive containing musical state and original sound bytes extracted
   only from the SHA-pinned FM-1_803 firmware, uniquely identified by their
   individual hashes. Include the entire firmware for exact factory drum and
   preset sound restoration reference.
7. Verify all ZIP members and hashes before publication, then refuse
   accidental overwrite using an atomic hard link.

## Not a live sample swap

The FM-1_803 receiver has no persistent one-copy sample pool and cannot
activate packets. The firmware source's manufacturer VM `0x93000..` owner
must not be replaced with a speculative writable partition. Project upload
(0x12/0x13/0x14) intentionally is **not** added to this backup feature.

The archive captures **current musical state at SAVE time**, not an ongoing
recording of subsequent edits. It includes the original FM-1_803 active
phrase audio. It cannot represent future user-installed samples until a
separate authenticated device readback and archive scheme exists.

## What must be physically tested

The BB72 readback protocol is present in the existing firmware, but we have
not physically tested it against FM-1_803 yet. The app must refuse to claim
success on protocol errors, stale generation, bad CRC or FX section absence.
Once a first real archive succeeds, inspect the manifest and test recall
separately before treating it as an authoritative restore route.
