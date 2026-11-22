# B179 — FM821 read-only sound backup, implemented for the COMPLETE Companion

## Background / user-specific constraint

**Never retry M-Flasher as a prerequisite.** Owner previously tried it; this FM-1 uses a nonstandard bootloader, and standard M-Flasher/ROM-entry commands do not work. Nothing in B179 assumes the stock bootloader, installs a new loader, invokes a firmware update or alters the installed **FM-1_821** firmware.

The B177 ROM-light native app recovered 188,496 bytes versus B176, but BBD1 is still part of the one-copy application CRC. The B178 power-cut simulation demonstrated unsafe intermediate CRC states. **B177 DO NOT FLASH** until independent rescue/provisioning and current custom-kit readback are established.

## What B179 now implements (code in COMPLETE Companion's repository)

New modules:
- `companion/bboy_beta179_fm821_readonly_backup.py`: FM821-specific backend. It does not modify or monkeypatch FM816's `bboy_beta129_profiles.py` or physical NOR writers.
- `companion/bboy_beta179_fm821_backup_ui.py`: **review-only** subclass of the existing full Companion `bboy_beta130_restore_ui.RecoveryPanel`, adding an FM821 backup area in the existing Backup / Restore view. All previous edit, project and FM816 restore tools are inherited; no standalone app. **Not installed or activated in Companion 1.3.11 yet.**
- `tests/beta124/test_beta179_fm821_readonly_backup.py`: host-only tests with true 56-sector ciphertext and actual BBD1 parser; no device contact.

The FM821 backend performs:
1. Select the already working B-Boy USB MIDI input/output. Query the **actual FM-1_821 identity** before sending any bulk read. Exact FM-1_816 / FM-1_994 / unknown device ID STOPs; no bypass of the original client identity policy.
2. Validate 0x03 A/B/C, 0x04 DX7/Bass and 0x05 drum read-only wire geometry. The new 0x05 exchange allows **only** operations `CAPS=0x20` and `READ=0x27`; cannot generate `BEGIN`, `SELECT`, `DATA`, `SEAL`, `VERIFY`, `ABORT` or any NOR write operation.
3. Reuse only existing `beta100_sample_swap._read` (READ_BEGIN/READ/READ_END) twice for A/B/C, and `beta110_dx7_swap._read_bank` twice for full 50 DX7 + 10 Bass data. **Require complete, matching banks**, never call their existing `send` routines.
4. For **each of all 56 original 4-KiB BBD1 sectors**, use read-only 32-B `READ` with 128 chunk indices, twice. This is **14,336** 32-B read replies, producing two matching 229,376-B captures; validate the actual encrypted physical NOR data with original per-address JieLi XIP decryption and original BBD1/BN25 metadata+all 16 pad CRCs.
5. Recheck FM-1_821 identity after releasing the MIDI ports; reject if changed. Fail closed on any missing sample, corrupt bank, wrong nonce/index/length, sector mismatch or USB timeout. Host-side consumer only writes an archive **after all physical readbacks pass**.
6. Save a new immutable FM821-only library with full `A.ulaw`, `B.ulaw`, `C.ulaw`, `dx7_bass_bank.bin`, original encrypted `drums_raw_encrypted.bin`, decrypted `drums.bbd1`, and editable `drums.bbdk`. All entries carry SHA-256, CRC32 and length; local archive is verified independently and cross-compared to physical ciphertext before atomic publish.
7. Generate the **existing verified four-bank restore manifest** for A/B/C+DX7 (no automatic restore), in addition to FM821 read-only manifest `fm821_sound_backup.json`. New backups get unique UTC snapshot names. Existing unrelated files and original FM816 profiles are never overwritten.
8. The optional review UI uses `companion.bank_transfer.running` to prevent overlapping legacy sends and retains the original full tab instead of adding a separate application.

## Explicitly NOT completed / not certified

- **FM821 physical read hardware trial** has not occurred; zero claims of a proven full current custom-bank backup until actual owner readback and independent verification.
- **Complete Companion 1.3.11 installer / integration:** UI adapter is review-only; do not replace an installed module or claim a working clickable button without a pinned and audited owner Mac Companion app source/runtime and a controlled installer. Existing full Companion 1.3.11 remains untouched.
- The full song/project BBP1/BBP2 snapshot is NOT included in this sound-only archive. Existing Companion project backup is a separate action and must be verified as such.
- The bootloader, flash chip ID, keys, app image, VM area, FX/snapshots are NOT captured by this app-level sound backup. It is NOT an independently restorable full NOR backup and does **not** solve ROM-light firmware recovery after an unbootable app.
- B177 remains **DO NOT FLASH**, notwithstanding its 188,496-byte application-size saving. No firmware/FWSC/NOR/USB **write** code added.

## Developer host commands (NO device)

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm821-b179-companion-readonly-backup-review
# If already local: git switch feature/fm821-b179-companion-readonly-backup-review
# and git pull --ff-only origin feature/fm821-b179-companion-readonly-backup-review

python3 -m unittest discover -s tests/beta124 -p 'test_beta179_fm821_readonly_backup.py' -q
```

This branch does NOT require a firmware native link and does NOT create an installer or FWSC. **Do not run a physical backup merely because these offline tests pass.** Owner hardware read-only rehearsal should follow an audit of the exact installed Companion 1.3.11 app and proper UI integration, plus an explicit review of project preservation.

## Next step

B179a: independently examine the owner's installed complete Companion 1.3.11 bundle and safely clone it with an added FM821 backup panel, preserving editor, transport, projects, existing workflows and signed native host. Authorize a controlled **read-only FM821 backup** then verify the two complete physical captures and saved on-disk profile. Separately design B180 bootloader-independent recovery for the actual nonstandard bootloader; do not substitute an unverified M-Flasher command.


## B179a separate full Companion 1.3.12 clone (review installer — NOT yet run on owner's Mac)

`scripts/install_beta179_fm821_complete_companion_v1312.py` now reads **the exact already installed** `~/Applications/B-Boy Companion Beta 1.3.11 FM821 Complete.app` by default and uses the existing B166 full-runtime `audit_runtime` gate, identity and FWSC SHA/size check.

It permits **exactly one** original latest `import bboy_beta132_quick_ui as recovery` entrypoint import, then switches only that import to `bboy_beta179_fm821_backup_ui as recovery`. The new panel now extends **bboy_beta132_quick_ui.RecoveryPanel**, rather than reverting to the older 1.3.0 UI. It preserves Quick Compare, portable profiles, project backups, all four-bank restore widgets, writers and audio editors.

The script clones the original app to NEW `~/Applications/B-Boy Companion Beta 1.3.12 FM821 Read-Only Complete.app`, adds exactly TWO new review-tested Python modules, updates only cloned Info.plist app name/identifier, invokes the original pinned native app signer, independently compares ALL unchanged Python modules / Mac launcher / original FM821 and inherited firmware resources byte-by-byte against the original, verifies patched entrypoint and new modules and the original B166 full Companion contract before publishing. **It never deletes, renames or replaces 1.3.11; no firmware/NOR/MIDI/USB writes or FWSC creation.**

Safe Mac inspection first:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch --track origin/feature/fm821-b179-companion-readonly-backup-review
# For an existing local branch: git switch feature/fm821-b179-companion-readonly-backup-review
# then git pull --ff-only origin feature/fm821-b179-companion-readonly-backup-review

python3 -m unittest discover -s tests/beta124 -p 'test_beta179*.py' -q
python3 scripts/install_beta179_fm821_complete_companion_v1312.py --preflight
```

The install action must be reviewed after the above read-only result:

```bash
python3 scripts/install_beta179_fm821_complete_companion_v1312.py --install
```

That action **only creates a separate Mac app clone**, not an FM-1 firmware update or hardware trial. A real FM821 device read is a separate user-initiated action from the new Backup/Restore pane, not triggered by installing it. Do not attempt a B177 firmware update regardless of backup status.

CI fake-complete-app tests check no-overwrite, original executable, original Python modules, original firmware assets, exact Quick Compare inheritance, wrong parent/version rejection, unexpected add-on rejection and signer handling. Actual owner Mac 1.3.11 runtime/signing compatibility remains to be verified by the preflight.


## B179 owner Mac preflight STOP correction — 22 November 2026

Owner's **actual** installed full Companion 1.3.11 correctly STOPped at:
`STOP B179 full Companion 1.3.12: expected latest full 1.3.11 Quick Compare runtime import absent`.

**Diagnosis:** The initial B179 installer mistakenly expected `import bboy_beta132_quick_ui as recovery` in `bboy_companion.py`. The repository's known-good **B166 installation lineage** selects its complete RecoveryPanel inside **`bboy_beta128b_crate.py`**, and explicitly accepts **three** audited parents:
`bboy_beta132_quick_ui`, `bboy_beta131_portable_ui`, or `bboy_beta130_restore_ui` (all `as recovery`). The initial B179 requirement was incorrect; no user app was modified.

**Fix in B179:** target `bboy_beta128b_crate.py`, discover exactly one of the three B166-supported import statements, require the selected module exists as non-symlinked file and actually defines a `RecoveryPanel` class, then replace **only** the existing selected import with the B179 adapter. Make the added `bboy_beta179_fm821_backup_ui.py` subclass the **same** selected parent (as `previous`) rather than forcing Quick Compare. Preserve all other runtime modules byte-identically. Ambiguous, custom or absent imports still STOP; no generic string replacements across unrelated modules. New host tests exercise all three parents and reject duplicate/unrecognised imports.

Retry read-only `--preflight` on the updated B179 branch before `--install`. The working 1.3.11 app remains unchanged. This correction does **not** approve B177 ROM-light firmware installation or prove physical drum backup.


## B179 owner Mac install STOP: native executable changed by legitimate codesign — 22 November 2026

The owner ran preflight and confirmed **PASS** on the actual full FM821 Companion 1.3.11, with **112 Python runtime modules**, the current `bboy_beta132_quick_ui` parent, all physical writer modules unchanged and original FWSC SHA `3f1eca2a0971ed0895c23d3b957ea34b3026926a5c386b9e210dbe013b9e80a2`. Owner Mac host tests: 14/14 PASS.

The **separate app clone** then STOPped:

`STOP B179 full Companion 1.3.12: native Mac Companion executable changed`

The source parent was not touched; the B179 staging directory was removed on STOP. **Root cause:** B179's final comparison demanded an EXACT match between the signed cloned native executable and the existing signed source executable *after the clone's Info.plist identity and CodeResources were changed*. The inherited B124/B166 trusted signer uses `/usr/bin/codesign --force --deep --sign -` and deliberately modifies native Mach-O `LC_CODE_SIGNATURE` and/or `__LINKEDIT` bytes. That legitimate re-sign must not be confused with pre-sign tampering.

**Corrected procedure in B179 installer:** After copying the complete app and adding the reviewed FM821 backup pane, run the full byte-identical module/FWSC/native launcher audit **before signing**, including an exact binary byte comparison. Only then call the original inherited trusted codesign function. Run complete module/FWSC/Info.plist audit again **after signing**; allow native executable bytes to differ **only under macOS after a real Mach-O magic check and successful `/usr/bin/codesign --verify --deep --strict` of the entire new clone**. Linux/CI code signing is a no-op and still REQUIRES executable byte equality after the staged signer. Refuse symlinks, missing native launchers, code-signature failure, or unexpected modification before signing. Test the intended signing allowance with a simulated ad-hoc Mach-O signature mutation, reject pre-sign tampering, reject bad signature and reject any executable change outside macOS.

**This does NOT bypass any code-signing security, remove native verification, or loosen physical flash permissions.** Parent full Companion 1.3.11 stays installed and unchanged. New Mac 1.3.12 still needs owner rerun and a successful clone + manual GUI review; the real FM821 sound-backup hardware trial is not yet proven, and B177 ROM-light firmware remains DO NOT FLASH.
