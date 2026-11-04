# Beta 1.2.3 / FM-1_812 — Lean DX7 firmware + factory sound pack

**SUPERSEDED CANDIDATE:** This document describes the first DX7-only FM812
review build, which correctly saved 6,592 application bytes but **does not
include replaceable Bass voices**. The final proposed FM812 revision must
instead follow [`BETA123_FM812_DX7_BASS_MIGRATION.md`](BETA123_FM812_DX7_BASS_MIGRATION.md)
using `scripts/beta123_fm812_with_bass.py`, `scripts/beta123_bass_preflight.py`
and the updated full Companion. **Do not flash the older DX7-only FM812 image.**

**Status:** Review-only developer candidate, NOT installed and NOT approved for flashing.
The owner has hardware-verified FM811 A/B/C transfers and two successive DX7
NOR bank swaps; ROM-free FM812 boot and audio are NOT yet tested.

## Owner Mac build evidence — 4 November 2026

The owner ran the native JieLi `--package-review-only` build and the
independent read-only preflight on the Mac checkout. Reported output:

| Check | Observed |
| --- | --- |
| Native JieLi link | PASS |
| FM811 linked application | 346,992 bytes |
| FM812 linked application | 340,400 bytes |
| App bytes recovered | **6,592 bytes** |
| Redundant DX7 ROM voices removed | 6,400 bytes |
| RAM remaining | **3,936 bytes** |
| Independent FM812 preflight | PASS |
| Bootloader / CFG / VM / nonflash members | unchanged |
| FWSC SHA-256 | `e53b7c301c104f034cbcbe649ef5da6248639e38ce209ae17488b3b30f0dda2a` |

**Important:** these results are owner-reported Mac tool outputs. The
firmware image itself is generated locally, ignored by Git, and was not
uploaded for an independent binary inspection in this record. No hardware
FM812 flash, missing-bank fallback test or sound-bank preservation test
has occurred. Firmware application space reclaimed is **not** extra
user-writable NOR capacity.

**Next gate:** double-read and archive active FM811 A/B/C + DX7 NOR using
`python3 scripts/beta123_backup_active_nor.py --port Felucca`, confirm
matching SHA-256 for all four saved files, and retain the exact FM811
rollback image separately. Only then consider the separate FM812 Companion
preflight and owner-controlled firmware trial.

## Why this stage exists

FM808 already removed 230,400 bytes of literal A/B/C factory phrases, and
the owner verified the NOR samples played after reboot. FM811 added a physical
DX7 bank at 0xD9000–0xDAFFF, but its firmware still carries the redundant
6,400-byte packed Lean50 factory DX7 voice array.

This stage removes that **single verified packed array** from the application
and preserves the current 128-ID preset map, BK11 bank parsing, FM synthesis
algorithms, existing USB 0x03/0x04 protocols, A/B/C and project storage,
and separate diagnostic synth voices. If the NOR bank is missing or invalid,
a zero-output voice is returned with a NO DX7 NOR label. This condition needs
a live hardware test; it is not a backup sound library.

Removing 6,400 bytes of source data does **not** automatically add 6,400 bytes
to the mutable NOR sample pool. The real savings are determined by the
JieLi linked binary size report, and the firmware flash partition remains the
same size. No new NOR sectors have been allocated.

## Proven parent (from owner-flashed FM811 release)

- FM811 .fwsc SHA-256: 76a5887add7338bda10ae44e6bc902cbc97fb832e4bbaaeb1e1114c53fc2d78c
- Linked application SHA-256: 2e2a2e640163d476ce96179182ba095a39f4b0b7f5468989e131eb2bf0a140d3
- Linked application length: 346,992 bytes
- Linked source SHA-256: 65266c4c7d6848cc74ddd466b459a75d687ebd9da593fda6f13985565df1d917
- Original 50-voice Lean50 packed VMEM SHA-256:
  c874f8f1f38fe807d13ed117baaf29e3098732747cc14d05f6a06b8f15cb7d15
- FM808 base .fwsc SHA-256: 6e84deedce18bf38284b267631622375202f7dea13ddd812ef4398050c41ad2e

The builder regenerates FM811 via its strict audited parent chain and
**stops if any source or linker hash differs**. This prevents silently
subtracting an audio array from an unknown firmware revision.

## Mac source tests and real JieLi review build

Keep working FM811 firmware and audio backups outside Git. If the repo is on
main with no local edits, fetch this feature branch without overwriting main:

~~~bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch -c feature/beta123-dx7-nor-only --track origin/feature/beta123-dx7-nor-only

python3 -m unittest discover -s tests/beta123 -v
python3 scripts/beta123_dx7_nor_only.py --source-only
python3 scripts/beta123_dx7_nor_only.py --link-review
python3 scripts/beta123_dx7_nor_only.py --package-review-only
python3 scripts/beta123_preflight.py
~~~

All three commands are offline/device-safe; only --link-review and
--package-review-only invoke the installed Mac JieLi linker. The package-review command generates the **review-only** FM812 .fwsc in
hardware/ac791n/build/beta123_dx7_nor_only/ and a report with the actual
linked bytes saved, app SHA and RAM headroom. The independent preflight
reopens that package to check firmware identity, CRCs and untouched vendor
flash sections. Neither command flashes anything.

### FM812 Companion compatibility (separate clone)

Existing Beta 1.2.2 Companion intentionally rejects unrecognised firmware
identities, including FM812. Before any hardware upgrade, run:

~~~bash
python3 scripts/install_beta123_fm812_companion.py --check
python3 scripts/install_beta123_fm812_companion.py --install
~~~

The second command creates a separate full Beta 1.2.3 Companion from the
working installed Beta 1.2.2 app, changing only the explicit identity gates
on the proven A/B/C swap, recovery and DX7 transfer clients to FM-1_812.
The original Beta 1.2.2 FM811 app is left intact and remains the recovery
transfer UI. The new app is untested on actual FM812 hardware.

### Read-only live FM811 backup required before a future flash

With FM811 installed, playback stopped and Felucca connected:

~~~bash
python3 scripts/beta123_backup_active_nor.py --port Felucca
~~~

This performs two physical USB readbacks of A, B, C and the current DX7
bank, verifies equality, and saves standalone .ulaw and .bin files with a
SHA-256 manifest under ~/Documents/FM1 B-Boy/FM811_PreLean_NOR_Backups/.
It never sends a destructive BEGIN. Do not proceed to a firmware flash
without a successful verified backup and the saved FM811 rollback image.

## Prefilled factory pack — separate from application firmware

Prepare a package from a known-good verified A/B/C audio set and BK11 bank.
The four files can be the outputs from the preceding live backup. Substitute
actual full paths to the data files:

~~~bash
mkdir -p "$HOME/Documents/FM1 B-Boy/Factory Sound Packs"
python3 scripts/beta123_factory_soundpack.py --build \
  --a "/path/to/verified/A.ulaw" \
  --b "/path/to/verified/B.ulaw" \
  --c "/path/to/verified/C.ulaw" \
  --dx7 "/path/to/verified/dx7_bank.bin"

python3 scripts/beta123_factory_soundpack.py \
  --verify "$HOME/Documents/FM1 B-Boy/Factory Sound Packs/BBOY_ABC_DX7_Factory_Pack_V1.zip"
~~~

The sound pack ZIP carries four fully SHA-verified files and a manifest.
**It is not flashable firmware**, and no automatic NOR installation is added
in this stage. When the FM812 hardware path is proven, Companion can
independently restore the factory sounds to their existing physical NOR slots
using the already proven and explicitly confirmed transfer controls.

Later drum-pad and bass-bank migration must first have their own verified
playback, storage ownership and transfer protocols. No new NOR allocation is
claimed for those future sounds.

## Hardware gates before approving any FM812 flash

1. Baseline and transformed source hashes and real JieLi link checks pass.
2. Size report shows actual application space recovered with RAM headroom.
3. FM811 current A/B/C and DX7 read-only double backups are completed, verified and saved.
4. FM811 experimental and FM808 rollback firmware images are retained off-device.
5. A separate FM812-capable full Companion is successfully installed and verified.
6. The new .fwsc receives an independent preflight checking manufacturer
   bootloader/CFG/VM boundaries and identity before owner-directed M-UPGRADE.
7. If flashed later: test boot without a bank (safe silence), boot with existing
   bank, A/B/C and DX7 persistence, projects, sequencer, audio and transfer.
8. Any future "factory preloaded" image or updater must prove that it does not
   corrupt OEM VM, existing sample sectors, DX7, projects or NOR ownership.

FM811 remains the known-good recovery checkpoint. Rollback firmware alone
does not restore any NOR bank erased by an updater. The B-Boy-only DX7 region
also overlaps stock Sloop USR3; vendor firmware compatibility is not assured.

## Files

- scripts/beta123_dx7_nor_only.py — parent-pinned source rewrite, real linker
  report and separate FM812 review-only firmware packager.
- scripts/install_beta123_fm812_companion.py — isolated full Companion clone.
- scripts/beta123_backup_active_nor.py — double read-only physical backup.
- scripts/beta123_factory_soundpack.py — validated offline factory sound archive.
- scripts/beta123_preflight.py — independent read-only FM812 .fwsc validation.
- tests/beta123/ — fail-closed host tests, no device access.
