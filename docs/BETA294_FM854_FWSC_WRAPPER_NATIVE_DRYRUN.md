# B294 — Exact FM854 FWSC wrapper / B290 native program dry-run

**18 December 2026. Review-only.** No new firmware image, no FWSC package, no MIDI/USB/device access, no sample replacement, no project edits, and no flash authorization.

## Accepted B293 upload

The owner's uploaded `B293_FM855_DRUM_ONLY_HARDWARE_TRIAL_PREFLIGHT_REVIEW_ONLY.zip` SHA-256 is:

`242f2fd78d0af540d6e08354efa36b6596ab9e749c1696f47b3f9edc6681d100`

The upload has a valid ZIP CRC and two files (`receipt.json`, `HARDWARE_TRIAL_OUTSTANDING_GATES.txt`); receipt status is `PASS B293 EXACT NATIVE+EMULATOR+ROLLBACK INVENTORY - REVIEW ONLY`.

Source-evidenced B293 findings: exact B288 native ELF, B290 integrated image SHA `3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304` (185,148 B), nine exact native overlay call sites, 5,876 B free static RAM (2,804 B beyond reserve), and 13 original flash-guard wrapper uses. B292 3/3 bounded silent/flash-quiet emulator passes with 128 CPU1 seq/ACK/joins in each CPU1 case. Exact FM854 rollback file present on the owner's Mac and SHA matched.

**Not yet accepted:** a new firmware identity, a backup/restore of all current Companion sounds/projects, a full FWSC candidate, protected flash ownership, native CPU1 wall-clock deadlines, natural post-FLASH PLAY relaunch, or physical long-idle/SAVE stability. A B293 PASS cannot resolve or authorize these.

## Why this B294 is necessary

The B290 review was a native **application only** with a placeholder embedded identity `FM-1_994`; it is neither an installer nor an actual FWSC. The previous 166,820-byte 'app-to-bank gap' was computed against a code-side constant `0x5a000`, **not** independently located from the encrypted FM854 FWSC sample/bank metadata.

We must audit the actual rollback firmware package before declaring where its protected samples, configuration, ROM and project storage live. Older format references identify historical A/B/C sample offsets within `app.bin` (`0x45007`, `0x57c07`, `0x6a807`), but their applicability to FM854 needs independent confirmation. The manufacturer `VM` descriptor may overlap the experimental B-Boy `0xA0000..0xA3FFF` project journal; a valid package CRC alone never proves safe flash-sector ownership.

## B294 checks

On the Mac, hash-pin all inputs:

- The **exact owner B293 PASS ZIP** (SHA above).
- The exact B290 reviewed integrated application ZIP: `e2760aec34fdd1fc9947de5a55a75884bbf06c0f28b6238393e0735569d534fd`.
- The exact FM854 rollback package `FM854_Beta272_RESONANT_FAST.fwsc`: `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf`.

Read-only parse the outer 20 interleaved `FM-1_854` markers, cryptographic-format XOR obfuscation, JieLi UFW header and eight entry records, CRC-16/XMODEM for header/list and carried flash/OTA/tail entries, encrypted SFC region and seven JLFS directory descriptors. Verify app-area, app.bin and cfg-tool CRCs, physical app slot extent, manufacturer VM descriptor and any inherited protected-sector assumptions.

Compare the 185,148-byte B290 code prefix **in RAM only** with the original rollback's app slot: count byte differences, check fitting into the allocated slot, calculate suffix SHA and a historically referenced first-ROM gap. It does **not** write a patched image, rebuild CRCs, select an installable identity or assert that existing on-device sounds or project journal content survive an update.

The runner outputs `B294_FM854_FWSC_WRAPPER_NATIVE_DRYRUN_REVIEW_ONLY.zip` containing a machine-readable receipt and read-only gate notes. No `.fwsc` or replacement `.bin` is emitted. Any unexpected CRC, product identity, geometry or hash mismatch is a **STOP**, not an invitation to guess new offsets or disable checks.

## Mac commands

Use a clean branch switch without deleting any untracked fixtures:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b294-fm854-fwsc-wrapper-native-dryrun
    python3 -m py_compile scripts/beta294_fm854_fwsc_wrapper_native_dryrun.py
    python3 -m unittest discover -s tests -p 'test_beta294*.py' -q
    python3 scripts/beta294_fm854_fwsc_wrapper_native_dryrun.py

If B294 is already local, use `git switch feature/b294-fm854-fwsc-wrapper-native-dryrun` and pull `--ff-only` instead. The prior untracked `scripts/b276/` directory may contain the exactly pinned rollback, and the script reads it without modifying it.

Upload the output ZIP whether PASS or STOP. A PASS is a **package decoding / footprint inventory**, NOT a physical safety or hardware flash approval.

## Conditions for a separately reviewed candidate

A subsequent package authoring step must first establish correct **FM854/FM855 source-to-installed compatibility**, verified owner backup/restore, exact app identity and all UFW/JLFS CRC regeneration, original SFC and protected sector preservation, bank/project journal ownership, physical CPU1/audio timing and observed lifecycle safety. Any flashable output must be independently decoded and byte-compared, then approved by the owner by its exact SHA-256 before installation. Never install a review-only bin/ZIP.
