# B178 — ROM-light recovery and flash-ownership feasibility

## Decision

**STOP / DO NOT FLASH B177.** The genuine owner Mac native link proved 188,496 bytes of application flash recovered compared with B176, but it did NOT validate an installed custom drum kit, a recovery bootloader, blank-bank provisioning, or interrupted app-tail NOR recovery.

The 229,376-byte BBD1 drum bank is part of the single JLFS app.bin: physical address 0x5A000..0x91FFF, enclosed by 0x4120..0x920DB app body and its CRC16. B126 USB05 requires an existing valid bank on BEGIN. The B125 BN25 trick preserves the final app CRC but does not preserve it at every intermediate erased/programmed state. Bootloader behaviour when this CRC differs is UNKNOWN, not a proven brick or recovery.

## Exact known flash ownership

| Address | Extent / purpose | Status |
| --- | --- | --- |
| 0x00000..0x03FFF | OEM bootloader in the 0x93000-byte flash member | Must preserve; bad-app rescue unproven |
| 0x4000 / 0x4020 / 0x4040 / 0x4060 | JLFS app_area / app / cfg / VM descriptors | CRC16 descriptors, source-verified |
| 0x4120..0x920DB | Complete JLFS app body, 581,564 bytes | App-body CRC includes BBD1 |
| 0x5A000..0x91FFF | BBD1, 56×4KiB sectors; 2 metadata + 54 sound | Not an independent region |
| 0x92000..0x920DB | 220-B app-tail remainder | Preserve; do not repurpose |
| 0x920DC..0x9225A | 383-B original cfg | Preserve |
| 0x93000 | End of encrypted flash.bin member | NOT a complete physical-flash dump |
| OEM VM descriptor | Offset 0x93000, length 0x56000 | Lives outside flash.bin; live contents unproven |

Source evidence: scripts/stageaz_fwsc.py, scripts/stagebe_package.py, scripts/beta125_crc_neutral_drum.py, hardware/ac791n/project/beta124_app_drum_bridge.c and beta126_drum_wire_core.h. Chip ID and bootloader recovery remain unmeasured.

## Implemented read-only B178 auditor

- scripts/beta178_fm821_recovery_feasibility.py SHA-checks all four members of the exact owner B176 and B177 native-link archives, including linked C, app BIN, ELF32 and memory receipt. It does not equate the linked BIN with a complete installable firmware.
- It optionally accepts an EXISTING full FWSC and its exact FM-1_### identity, validates eight UFW members, original JLFS app/app_area CRC16, original app/cfg/VM lengths and BBD1 integrity without writing decrypted flash to disk or repackaging firmware. An existing FWSC is not an installed-device readback.
- It optionally checks two separately named, already existing decrypted 229,376-byte current BBD1 copies and ensures byte-identical content and complete BBD1/BN25 per-pad CRC. Two matching files are still NOT proof of physical-device identity or current user-kit preservation.
- It optionally checks the owner-only original 16-voice factory .bbdk archive by full per-pad SHA. This is NOT a user-custom drum-bank backup.
- It models synthetic valid BBD1/BN25 one-pad update and 4KiB erase, 32-byte, half-sector and intermediate sector-completion cutpoints entirely in Python memory. It verifies that a completed CRC-neutral update can share the original JLFS app CRC while interrupted intermediate states can fail it. **It cannot predict the real bootloader's behaviour or certify recovery.**
- It emits JSON to stdout; no FWSC creation, no device, MIDI, USB or NOR writes. Host tests check provenance, bank corruption/mismatch, strict storage geometry, and CRC-interruption hazard.

## Owner Mac commands — READ ONLY

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short --branch
    git fetch origin
    git switch --track origin/feature/fm821-b178-recovery-ownership-fault-audit

    python3 -m unittest discover -s tests/beta124 -p 'test_beta178_recovery_feasibility.py' -q

    python3 scripts/beta178_fm821_recovery_feasibility.py --simulate \
      --b176-native "/path/to/Beta176_FM821_Snapshot_Native_Link_REVIEW_ONLY.zip" \
      --b177-native "/path/to/Beta177_FM821_ROM_Light_Native_Link_REVIEW_ONLY_DO_NOT_FLASH.zip" \
      --factory-bbdk "/path/to/B177_Owner_FM821_Original_16_Drums_OFFLINE_RECOVERY_ONLY.bbdk"

If already on the branch, switch to it and use git pull --ff-only instead of --track. Optional existing custom-kit files use --current-bbd1-a and --current-bbd1-b. Optional full FWSC inspection uses --fwsc plus --identity. None of these commands obtains a device dump or installs a package.

## Work still required before a ROM-light physical trial

1. Back up the current **custom** 229,376-byte BBD1 and A/B/C, DX7/Bass, project, FX/config separately; verify physical readback, device identity and two independently checked copies. The owner's original-factory .bbdk is not sufficient.
2. Audit exact flash chip ID, original bootloader/config key, and a reliable recovery path even with invalid app CRC. An alternative loader remains strictly separate from this project phase.
3. Design and test full image + verified BBD1 provisioning without relaxing original B126 old-bank validation, and simulate recovery after interruption. Do not rely on two-phase CRC-neutral images as a replacement for rollback.
4. Finish physical restore-plan consent display and the Companion one-job scheduler; confirm cold project save/load and FMUS polyphony performance before any software or hardware trial.
5. Request separate explicit owner approval only after the above evidence and independent package/recovery review.

**B176** retains original factory drum fallback and is the safer resource-valid research baseline. The user's currently installed **FM821** and Companion remain untouched. **B177/B178: NO FWSC / DO NOT FLASH.**


## Independent external recovery lead — read-only M-Flasher assessment

The author-maintained [m-bootloader README](https://github.com/jvitkauskas/m-bootloader) describes **M-Flasher** as using a small on-chip loader to **read whole flash, including boot area and chip key**, and documents a ROM-download-mode path that does not depend on first installing m-bootloader. The alternative m-bootloader additionally provides key-held recovery/menu and firmware checksum checks, but changing bootloader should be treated as **separate, high-risk** work; ROM-light B177 does not need a replacement loader merely to save space.

Caveats from the same project: the stock firmware/boot chain has distinct update semantics and boot configuration, and **newer FM-1 revisions have used UC25HQ80 (JEDEC 0xB36014) instead of Puya P25Q80H**. The README warns that its replacement bootloader has been little tested on the newer part. **The owner's exact JEDEC ID, flash size, loader compatibility, full-flash backup, boot/app/VM contents, and reliable bad-app recovery have NOT been measured.**

**B178 recommendation:** research a **read-only M-Flasher physical flash/chip identity audit** first, with explicit owner permission for any eventual connection. Do not install m-bootloader, invoke erases, enter a physical ROM mode or present a utility as proven safe solely from public documentation. Preserve original boot/key/config; independently authenticate whole-flash backup against the actual owner device before using it as a recovery foundation.
