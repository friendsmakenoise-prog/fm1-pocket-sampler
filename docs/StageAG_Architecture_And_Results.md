# Stage AG — Single-copy assets, flash safety, and local phrase archive

## User-confirmed workflow (28 October 2026)

* **Phrase samples A/B/C:** only one *active* version required on the FM-1. A swap replaces the old phrase; Companion should first request a backup and, in initial releases, allow a swap only from an independently verified blank project. Existing chop timing/sequence content must be versioned alongside the phrase. The previous on-device sample need not be retained as a second copy after a confirmed backup. A failed replacement may leave that one slot unavailable until restored from Companion; it must never make the firmware unbootable.
* **Sixteen drum sounds:** replacement changes sound playback while MIDI/step note positions remain the same. No mandatory backup prompt. The firmware will need a separate drum-asset type and address indirection.
* **One future shared audio pool:** fixed 76,800-byte slots are a stepping stone. Flexible A/B/C durations and drum-kit samples can share a bounded, sector-allocated pool in a later revision. This package makes **no allocation or ownership grant**.

## Physical layout — derived independently from FM-1_791 *final* FWSC

| Phrase | Physical start (inclusive) | End (exclusive) | Erase would cover | 4KiB sector collision |
| --- | --- | --- | --- | --- |
| A | `0x4C4B7` | `0x5F0B7` | `0x4C000–0x60000` | original app code/data and B |
| B | `0x5F0B7` | `0x71CB7` | `0x5F000–0x72000` | A and C |
| C | `0x71CB7` | `0x848B7` | `0x71000–0x85000` | B and subsequent app data |

Each 76,800B sample takes **19 sectors** when standalone (77,824B per reserved slot), with 1,024B alignment/padding overhead. Three single-copy slots need at least 233,472B (not counting headers and metadata). This is a **storage requirement**, not a grant of use for any sector.

The sample payloads above come from the exact audited FM-1_791 `.fwsc` *after* the linked sample carry-forward. Important: the ELF and `bboy_beta43.bin` contain the older pre-bank assets; simply archiving those would back up the WRONG audio. Stage AG verifies the compiled ELF/BIN source location, authenticates the encrypted FWSC/JLFS, extracts the final app sample payload, then requires the known `98ca2c82...` SHA-256 of all three samples.

**Additional hazard:** The manufacturer's JLFS app and app-area CRCs protect the embedded application image. Overwriting samples inside that image changes CRC-covered data. Boot and updater behaviour after a direct rewrite has not been proven safe, even if erase alignment were solved. Consequently, do not attempt direct in-app hot-writes. A genuinely independent, owner-authorised, non-boot asset region, or a separately audited firmware/asset partition architecture with safe CRC/update handling, is needed.

The existing two-copy B-Boy project journal is `0xA0000..0xA3FFF`, experimentally working on FM-1_790/791 but still inside manufacturer VM. Do not assume the remaining vendor VM sectors are available for new samples. **Current verified writable AUDIO allocation: 0 bytes.**

## What Stage AG actually implements

`companion/bboy_phrase_vault.py` and `scripts/stageAG-audio-vault.py`:

1. Validate SHA-pinned FM-1_791 or FM-1_792 review firmware, linked ELF and BIN, outer FWSC member CRCs, decrypted JLFS directory, app CRC and app-area CRC.
2. Derive sample locations from ELF symbols and confirm the linked image contains the expected pre-bank assets. Extract A/B/C from the **final** `.fwsc` and verify all 230,400 bytes against known custom-bank hash.
3. Compute physical 4KiB erase-sector intersections and reject all three in-place erases.
4. Create immutable `.bbcrate` zip with exact A/B/C audio, manifest and optional *user-supplied* Companion project export. The archive is verified before publication; existing backups cannot be overwritten. Verify/extract to a new local folder on Mac with checksum checks.
5. Model future replacement policy: **phrase requires verified blank-project state and matching verified audio+project backup; drum replacement does not require these; both require independently approved writable audio partition.** The current firmware cannot fulfil that last condition.

**Important limitations:** a `.bbcrate` containing no project export is **AUDIO ONLY**, not a saved beat. Supplying a project file is not proof that its contents correspond to the live device (the current firmware/Companion has no authenticated combined asset+project readback). Existing Companion cannot directly import this `.bbcrate` into FM-1; local re-extraction is supported today. This is a source-material archive to prepare the future Companion backup flow, **not** a finished one-button restore feature.

## Before any FM-1 playback/writer firmware

* Design and independently verify an owner-authorised, strictly bounded asset partition; project journal and OEM VM regions may not be silently repurposed.
* Partition headers and commitment records must reside outside mutable code; verify boot/update CRC behaviour and sector/page boundaries. One active copy per phrase is acceptable if failed uploads cannot corrupt firmware; a disposable upload buffer, pause/resume policy or re-upload recovery must be defined.
* Implement sample lookups through a per-slot address/length table, with audio rendering halted during erase/program and no flash XIP during NOR operations. No extra phrase copies required during normal playback.
* Track sample-identity/version in project backups so stored chops and sequence references are explicitly associated with the matching phrase, rather than an old ROM-bank hash.
* Add Companion **backup → confirm blank project → upload → device verify → activate** flow; **drum** swaps use **select pad → upload → verify → activate**, no backup prerequisite.
* Run host interrupted-write/fault tests, Mac JieLi linked-space and RAM audit, then independently inspect a REVIEW-only firmware before asking the user to flash.

No compiled firmware, NOR writes, device USB transfer, or Companion app installation is performed in Stage AG.
