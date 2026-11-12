# Beta 1.2.9 — First-use FM816 physical sound backups and user profiles

**11 November 2026.** Requested behaviour: a new owner should choose
a **blank folder**, connect an initialized B-BOY FM-1, create a
**first real backup from the unit itself**, then add named user
profiles or additional dated backups without overwriting earlier ones.

This is NOT another standalone app: it adds one simple section to
**Restore Sounds** in the complete musician-facing Companion.
The original A/B/C editor, Drum Samples, DX7+Bass, projects,
recording, local restore UI, firmware installer and USB transports
are all preserved byte-for-byte in the new app clone.

## Supported setup — do not overpromise stock firmware backups

The first working full *live read-only sound capture* uses the
**FM-1_816** USB identity and the actual firmware's:
- 0x03 A/B/C sample READ_BEGIN/READ/READ_END, each 76,800B;
- 0x04 combined DX7+Bass bank READ_BEGIN/READ/READ_END, 8,192B;
- 0x05 all 56 raw encrypted 4KiB physical drum-bank sectors, each
  4,096B, total 229,376B. The C receiver's **READ** gate supports
  any of 56 drum sector numbers while the FM-1 is idle; it does NOT
  require HOME+SELECT, which is for the destructive writer.

Each present physical data region is read **twice** and compared.
FM816's XOR/seed flash cipher is address-based; the captured 56 raw
drum sectors can be decrypted on Mac **without any FM816 FWSC file**.
The recovered BBD1 + BN25 metadata, all 16 audio CRCs, rates, lengths
and padding are independently validated. A complete editable
\`drums.bbdk\` archive is produced from actual physical bytes.

An unmodified factory FM-1 may NOT expose these read-only protocols.
The workflow **fails closed** with an explicit unsupported-firmware
message rather than pretending a new-user backup happened. **A
pre-upgrade factory-bank backup is not guaranteed possible with the
present code.** Users whose firmware lacks readback services need
a separately developed/supported manufacturer backup route or
must understand the possible loss of original user banks before
initial firmware installation. This software never auto-flashes.

## New UI — Restore Sounds

1. **Choose backup folder…** Select a real folder that is empty
   (Finder's harmless \`.DS_Store\` and \`.localized\` are accepted)
   OR an existing B-BOY profile library.
2. **Profile** initially says \`Main\`. Rename it to \`My Beats\`,
   \`Live Set\`, \`Studio\`, etc., or select an existing profile.
   Names are safe, path-free, limited to 40 characters.
3. With FM816 connected on Felucca, stop playback, open HOME and
   select **Back Up Connected FM-1**. A single read-only confirmation
   states the destination. The app reads actual present A/B/C,
   DX7+Bass and all 16 drums. Data is validated and committed
   only after complete double-read and local write checks.
4. **View Backups** lists already verified dated snapshots for the
   chosen profile; a complete four-bank snapshot can be selected as
   the source of the *existing* Restore Sounds actions.
5. Press **Back Up Connected FM-1** again for another timestamped
   snapshot, or type a new profile name for another independent
   collection. No existing files are replaced.

**Long-read note:** this makes thousands of 32-byte USB-MIDI READ
requests, especially for full 56-sector drums and A/B/C. The hardware
read duration is NOT yet measured. Keep FM816 idle/powered/connected,
and don't perform other transfers while readback runs. The UI uses a
worker thread and progress messages. There are no physical BEGIN/
SELECT/DATA/SEAL/VERIFY/COMMIT/ABORT write commands in the new reader.

## Folder format

A user-selected blank folder becomes a profile library:

\`\`\`
Chosen folder/
  .bboy-profile-library.json
  profiles/
    Main/
      snapshots/
        20261111T130000000000Z/
          profile_backup.json             # complete file hashes + identity
          A.ulaw                         # when slot contains audio
          B.ulaw
          C.ulaw
          dx7_bass_bank.bin              # when bank exists; BK11+BBS1
          drums_raw_encrypted.bin        # all 56 actual raw NOR sectors
          drums.bbd1                     # decrypted, validated 16-pad bank
          drums.bbdk                     # editable 16-pad sample kit
          manifest.json                  # complete original four-bank
                                         # restore schema, only if all 4 present
    Live Set/
      snapshots/
        20261111T140000000000Z/
          ...
\`\`\`

\`profile_backup.json\` contains SHA-256 for each file, exact device
FM816 identity, timestamp, profile, saved vs missing sound banks,
double-read attestation and whether this folder qualifies for existing
A/B/C+DX7 **four-bank** restore. Empty A/B/C slots or missing DX7 are
recorded as MISSING; they are never filled with arbitrary sounds or
wrongfully advertised as a complete restorable archive.

The existing \`bboy_beta124_abc_batch_restore.verify_archive\`
continues to verify four-bank snapshots whenever all four banks
are present. The saved raw drums and editable \`.bbdk\` are separate.
**One-button automatic restoration of custom drums across DIFFERENT
firmware image geometries is not provided in Beta1.2.9**: it needs a
verified new baseline/firmware memory and full CRC-neutral update plan.
The current USB writer still makes individual per-pad guarded updates.

Projects (\`.bboyproj\`) represent RAM song state and are not silently
included in these NOR sound backups. Use the existing Projects →
Save to Mac before changing firmware.

## Implementation

- \`companion/bboy_beta129_profiles.py\` — model: choose empty or
  pre-initialized folder; select profile; physical 0x03/0x04/0x05
  **READ ONLY**; reconstruct actual current BN25 BBD1 from
  address-derived sector cipher; save dated SHA-checked snapshot;
  independently verify snapshots before showing them for restore.
- \`companion/bboy_beta129_backup_ui.py\` — backed-up audio/folder
  and profile UI layered over the original \`RecoveryPanel\`, no
  replacement of existing A/B/C/DX7 transfer handlers. Long reads
  run on a worker thread, same app prevents simultaneous sends.
- \`scripts/install_beta129_profiles_companion.py\` — clones a
  complete installed Beta1.2.8B app to a **different** app
  \`B-Boy Companion Beta 1.2.9 Profiles FM816.app\`.
  Changes only \`bboy_beta128b_crate.py\`'s import to the new
  RecoveryPanel subclass and adds two modules. Every other
  original runtime regular file is compared byte-for-byte.
- \`tests/beta124/test_beta129_profiles.py\` — host synthetic
  56-sector raw cipher roundtrip; blank folder initialization;
  repeated profile saves and no-overwrite; physical 4-bank restore
  archive schema; partial slot tracking; wrong-firmware refusal;
  A/B/C double read, DX7 double read, drum 56-sector double read
  without write opcodes; exact full-app clone and tamper refusals.

## Developer Mac test / install

The 1.2.9 clone is based on the complete Beta1.2.8B app. If the
latter isn't already installed, install it first. Both builds leave
the proven complete 1.2.7/1.2.8A apps untouched.

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v

# Only if 1.2.8B is not installed yet:
python3 scripts/install_beta128b_practical_companion.py --check
python3 scripts/install_beta128b_practical_companion.py --install
python3 scripts/install_beta128b_practical_companion.py --check

python3 scripts/install_beta129_profiles_companion.py --check
python3 scripts/install_beta129_profiles_companion.py --install
python3 scripts/install_beta129_profiles_companion.py --check
open "$HOME/Applications/B-Boy Companion Beta 1.2.9 Profiles FM816.app"
\`\`\`

On initial GUI review, choose a truly empty folder or existing profile
library, then confirm the UI and current Felucca port. Performing the
first live backup is **READ-ONLY** (no NOR, firmware or sample changes)
but does require a real FM816 hardware USB connection and time. Do not
press any Restore/Send control during backup. The first live backup
has **not** yet been observed on user hardware; CI covers synthetic
USB responses and local file validation, not real traffic duration.

## Follow-up roadmap

- Add a guided first-connection/firmware compatibility screen: show
  installed identity, firmware requirements and a clear warning
  if pre-upgrade factory banks cannot be read.
- Make profile backup and restore discoverable from a single
  Profiles/Backup dashboard without developer terminology.
- Integrate Projects → Save to Mac into a coordinated collection with
  the sound profiles (without confusing RAM snapshot and flash data).
- Add a compatibility-gated batch drum replay only after testing
  with the firmware image installed AFTER the firmware update.
- Keep theme and page count stable, then hardware UI polish later.

## 11 November 2026 — FIRST SUCCESSFUL LIVE FM816 COMPLETE SOUND BACKUP

Owner has now run the real Beta1.2.9 physical read-only profile backup
on their FM816 Mac Companion and provided two screenshots proving:

1. `Back Up Connected FM-1` completed with **Backup verified** and
   **All sound banks present**.
2. New blank-folder library path was set to
   `/Users/frien/Documents/B-Boy Backups`, under profile **Main**.
   First saved snapshot shown in UI:
   `profiles/Main/snapshots/20261111T101930789934Z`.
3. The independent **Open verified four-bank backup folder...**
   action accepted that exact newly generated snapshot and displayed:
   **Verified: Samples A, B, C and DX7+Bass. Source firmware: FM-1_816**.

This is the first owner-observed *physical FM816-to-Mac full sound
backup and successful four-bank restore-archive recognition*, not just
host-synthetic tests or a manually assembled legacy archive. The
full 56-sector BN25 drum capture was included in the successful
backup completion, as indicated by the application. However no
independent external file/hash audit has yet been provided and no
physical restore has been performed in this interaction.

**Small visible UX issue:** the window title in the 1.2.9 screenshot
still displays **Companion 1.2.8B**. This is inherited from
`bboy_beta128b_crate.CrateHome` which calls `root.title(...1.2.8B...)`.
Correct in a subsequent non-destructive full app clone (do not overwrite
the working 1.2.9 install merely for a caption).

Next recommended validation: create a SECOND dated snapshot under Main
or a separately named profile, open **View Backups**, and confirm all
snapshots remain available. This should be read-only; do NOT initiate
a physical **Restore Samples / Restore DX7+Bass** merely to validate
backups. A proper firmware-after-update restore compatibility wizard
remains future work.

## 11 November 2026 — MAIN PROFILE VIEW-BACKUPS FINDER METADATA FIX

Owner confirmed that two separate physical backups were saved under
`Main` and provided a screenshot of **View Backups** failing with
`unexpected profile snapshot entry`. A separate newly created
`Main2` profile successfully displayed a fully verified snapshot
(`20261111T103745750535Z`), proving the general profile-list path
works. The exception is thrown by
`bboy_beta129_backup_ui.list_snapshots` when an entry directly inside
`profiles/Main/snapshots` is **not a directory**. Finder's
`.DS_Store` or `.localized` files, or small AppleDouble `._*` files,
are a likely cause; the screenshot alone does not identify the exact
offending filename, so do not claim it has been inspected.

**Fix**: list_snapshots now ignores only real, nonsymlinked,
size-bounded macOS metadata files. It STILL validates every actual
dated snapshot using `verify_snapshot`, with all CRC/SHA-256 and
current drum raw/BN25 integrity checks intact. Unknown files,
symlinks or unsafe "metadata" remain hard failures, but the new
error identifies the filename rather than a generic error.
**No deletion, rename or rewrite of any profile or snapshot**.

Regression exercises two physical-style snapshot folders under Main,
plus `.DS_Store`, `.localized` and `._*`, and confirms both valid
backups display with original files intact. Unknown files/symlinks
and oversized metadata are rejected; installed old transfer clients
are unchanged.

Non-destructive app-only patch installer:
`scripts/install_beta1291_profile_browser_fix.py`.
Clones installed working **Beta1.2.9 Profiles FM816.app** into NEW
`B-Boy Companion Beta 1.2.9.1 Profiles FM816.app`; changes only
`bboy_beta129_backup_ui.py` and inherited window title
`Companion 1.2.8B` → `Companion 1.2.9.1`.
All other full runtime modules and 1.2.9 installed original are
preserved byte-exact.

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v
python3 scripts/install_beta1291_profile_browser_fix.py --check
python3 scripts/install_beta1291_profile_browser_fix.py --install
python3 scripts/install_beta1291_profile_browser_fix.py --check
open "$HOME/Applications/B-Boy Companion Beta 1.2.9.1 Profiles FM816.app"
```

**No FM816 device or firmware access during installation.** Open the
existing `/Users/frien/Documents/B-Boy Backups` library, select
profile `Main`, then choose **View Backups**. The two original
dated backups should both appear; select either to verify it for
Restore Sounds. Do not press physical Restore until desired. If it
still refuses, its new error identifies the exact unexpected filename
for a targeted safe follow-up.

## 11 November 2026 — Beta 1.2.9.2: open populated folders and existing profiles

Owner reported that **Main** could no longer be selected for
viewing backups because the folder was **not empty**. This is a
different issue from the earlier `.DS_Store` snapshot-listing
error: `bboy_beta129_profiles.library` was designed to accept
only (a) an empty path or (b) the EXACT root of a valid B-BOY
library. The normal macOS picker can return
`B-Boy Backups/profiles/Main` instead, which is populated and lacks
the library marker at that nested level.

**New user-friendly behaviour:**

- Choosing an **empty folder** still initializes that chosen folder
  as the profile library during the first read-only backup.
- Choosing **B-Boy Backups**, even if it also contains unrelated
  normal files, accepts it when it has the valid
  `.bboy-profile-library.json` marker and `profiles/` directory;
  existing files remain untouched.
- Choosing **B-Boy Backups/profiles/Main**, its
  `snapshots/` container or an individually verified snapshot
  automatically finds the owning library root and preselects
  profile **Main**. No need to navigate to the exact parent.
- Choosing an **arbitrary nonempty folder** without a known library
  offers to create one NEW dedicated `B-BOY Profiles` child inside
  it, with explicit confirmation. All other folders/files in the
  selected directory are left untouched. Declining makes no changes.
- A corrupt library marker, an unsafe/symlinked location, a
  nonempty unrelated `B-BOY Profiles` child, an unexpected snapshot
  or damaged checksum still triggers an explicit STOP. Existing
  backups are never deleted, renamed or overwritten.

The earlier `View Backups` Finder metadata fix remains active;
every true snapshot still undergoes full SHA-256 / BBD1 validation.

Changes made to `bboy_beta129_profiles.py` and
`bboy_beta129_backup_ui.py` only; all existing physical FM816
A/B/C, DX7+Bass, 16-drum transfer/sound and backup functions are
unchanged. `scripts/install_beta1292_flexible_backup_folder.py`
clones installed complete **1.2.9** (not 1.2.9.1) to a NEW
`B-Boy Companion Beta 1.2.9.2 Profiles FM816.app`.
It patches only the backup model, backup UI, and stale window
title, verifying all other full Companion runtime files
byte-identical. The 1.2.9 and 1.2.9.1 original apps and all
on-disk backup files stay intact. The legacy 1.2.9.1
installer now uses an immutable frozen copy of its own known-good
browser so it cannot accidentally install the newer 1.2.9.2 UI
without its required matching model.

**185/185 host regression tests PASS** on GitHub Actions
`43008791367`. Tests exercise two dated Main snapshots, direct
profile/snapshot selection, preexisting user files, refusal when a
separate child is declined, explicit confirmation when created,
safe existing library with unrelated files, corrupt marker and
linked-folder rejection, and a full clone with physical sound
sender preservation. This is not yet native Mac UI-validated.

### Mac installation, no firmware or device operations

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v

python3 scripts/install_beta1292_flexible_backup_folder.py --check
python3 scripts/install_beta1292_flexible_backup_folder.py --install
python3 scripts/install_beta1292_flexible_backup_folder.py --check

open "$HOME/Applications/B-Boy Companion Beta 1.2.9.2 Profiles FM816.app"
```

From **Restore Sounds → Choose backup folder**, select
`~/Documents/B-Boy Backups/profiles/Main` directly, or choose its
parent `~/Documents/B-Boy Backups`; both should resolve to the
existing library, with profile Main selected. Then click
**View Backups**. The two already saved snapshots should be listed.
No backup capture and no physical Restore/Send are required.

If the user chooses an unrelated nonempty sample folder instead,
the app requests permission to create `B-BOY Profiles` inside.
It will not mark or rewrite the unrelated files.
