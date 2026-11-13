# Beta143 — FM816 project recovery after LOAD FAILED (13 November 2026)

**Incident:** User saved a real musical project with Companion 1.3.3,
turned off FM-1_816, then saw **LOAD FAILED** on attempting flash recall.
Attempted **Projects > Send project to FM-1** displayed an obsolete
FM790-era firmware allow-list, incorrectly excluding FM-1_816.

## Critical distinction: two independent failures

1. **Companion backup vs RAM upload**: 1.3.3 fixed the read-only
   BBP1 backup flow but expressly retained the earlier Project Sync
   upload whitelist. Screenshot error is a **host-side** policy check
   before destructive USB BEGIN, not evidence of a damaged `.bboyproj`.
2. **Onboard NOR SAVE/LOAD**: source `bb783_home_save_controls`
   handles HOME tap SAVE by making a RAM BBP1 snapshot followed by
   `bb785_save_after_snapshot`, which attempts to save into two
   alternated 8KiB NOR journal copies at **0x97000–0x9AFFF**. HOME
   hold SAVE (>=900ms) explicitly reads from flash using
   `bb785_load_or_restore`, validates BBP1/BBP2, then recalls.
   **There is no implicit boot-time flash recall** in the source.
   A Companion project download does not persist it in flash.
3. The original source uses distinct status messages:
   **RAM SAVED** means the RAM record exists, NOT proof of flash.
   **FLASH SAVED** means `bbu_save()` returned success after
   the journal readback/CRC/commit checks.
   **FLASH FAILED** means the flash writer returned failure.
   **LOAD FAILED** means missing flash reader, failed journal read,
   malformed BBP2 conversion, or unsuccessful Stage D musical
   validation. It does **not** distinguish these causes visually.
4. Source gap: `bb785_save_after_snapshot` has some early returns
   (e.g. failed section/payload capacity checks), and a failed
   BBP2 compression branch can leave the LCD displaying **RAM
   SAVED** rather than **FLASH FAILED**. This is a candidate
   reliability/UI problem to fix separately *after* physical
   NOR evidence, not proof of this incident's exact cause.

## New Companion 1.3.4 — deliberately FM816-only RAM recovery

Draft PR #9 on `feature/beta143-fm816-project-recovery`.

The new installer clones the **complete working 1.3.3** into a
**separate** `~/Applications/B-Boy Companion Beta 1.3.4 FM816 RAM Restore.app`.
It NEVER overwrites the original 1.3.3 or changes sound restoration,
Quick Compare, project file, read-only backup or mixer/FX modules.

Only Projects > **Send project to FM-1** is redirected from
the old `sync.send_to_device` FM790 whitelist to a separate
FM816-only, user-confirmed BBP1 RAM sender:

- Exact FM-1_816 identity required (no wildcard for future writes).
- Unmodified `.bboyproj` must pass desktop ZIP manifest and BBP1
  signature/version/CRC32/sections, plus valid 36/78-byte FX layout.
- STATUS `0x10` is performed **before** upload. Prepared bank
  SHA-256 must match the device's 32-byte bank fingerprint.
- The existing `sync._upload()` sends BB72 RAM-only
  `BEGIN(0x12)` / `WRITE(0x13)` / `COMMIT(0x14)`
  with nonce/index CRC reply checks and ABORT on failure.
  It does **not call NOR erase/program/M-UPGRADE** and cannot repair
  the flash journal.
- Upload replaces the existing **volatile RAM project snapshot**,
  then recalls it on-device after firmware validation; it DOES
  NOT write onboard FLASH. If USB COMMIT fails after BEGIN, the
  previous RAM snapshot may be invalidated: preserve the Mac
  backup independently and do not repeatedly retry blindly.

## Owner recovery sequence

1. Make **two Finder copies** of the working `.bboyproj` under
   distinct filenames before any upload. Never overwrite the
   original and never share complete raw flash dumps publicly.
2. Protect current NOR and sounds: **no new on-device HOME SAVE,
   no project flash erase, no M-UPGRADE, no new firmware**, no
   sound-bank transfers.
3. Confirm project file health in an existing local terminal with
   `python3 scripts/beta143_fm816_project_flash_triage.py
   --project "/path/to/copy.bboyproj"`. This checks ZIP manifest,
   BBP1 CRC, bank digest, and FX fields **offline**.
4. On a clean Git working tree, download and install the new
   separate Companion:

   ```bash
   cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
   git status --short --branch
   git fetch origin
   git switch --track origin/feature/beta143-fm816-project-recovery
   python3 -m unittest discover -s tests/beta124 -q
   python3 scripts/install_beta143_fm816_project_recovery_companion.py --check
   python3 scripts/install_beta143_fm816_project_recovery_companion.py --install
   python3 scripts/install_beta143_fm816_project_recovery_companion.py --check
   open "$HOME/Applications/B-Boy Companion Beta 1.3.4 FM816 RAM Restore.app"
   ```

   If a local branch already exists, use `git switch
   feature/beta143-fm816-project-recovery` and
   `git pull --ff-only origin feature/beta143-fm816-project-recovery`.
   Never force-reset a checkout with local changes.

5. Stop FM-1 playback, release all held keys, leave firmware at
   FM-1_816. In Companion 1.3.4 use Projects > **Open desktop
   project** and open the duplicated known-good file. Then
   **Send project to FM-1**, and approve the explicit RAM replacement
   warning only if the backup is safely duplicated. It should
   recall the song into live RAM. If an error occurs, stop and
   retain the exact message.
6. If playback matches the archived song, **do not immediately
   press hardware HOME SAVE**. We haven't diagnosed the flash
   failure; writing now could erase the oldest surviving committed
   copy. Leave the backed-up file safe and consider the RAM
   project temporary until NOR is investigated.
7. Report whether the original save showed **FLASH SAVED**
   (real committed NOR) or only **RAM SAVED** before power-off.
   The distinction separates user workflow / status confusion
   from a genuine post-commit flash recall failure.

## Offline journal diagnosis without connecting to the instrument

`scripts/beta143_fm816_project_flash_triage.py` always accepts
`--project existing.bboyproj` to report record generation, sections,
bank hash, FX schema and CRC/manifest validity **without editing
the file or sending MIDI**.

If the owner ALREADY has a trustworthy raw **1,048,576-byte NOR
backup** from the current flash state, or an exact pre-existing
16,384-byte extracted journal range, add
`--existing-raw-nor "/path/to/existing.bin"`.
It examines BBJP headers at 0x97000 and 0x99000, stored generation,
sector ownership/bank fingerprints, DONE commit markers, payload
CRC32 and whether an uncompacted BBP1 payload equals the Mac song.
It doesn't extract private musical content, decode compact BBP2,
or access/erase/program the device. A historical older dump
**cannot** establish the current flash contents.

The existing FM816 USB05 read-only diagnostic is **scoped to drum
sectors**. It is not a safe way to read arbitrary project sectors.
The StageM 1MiB SysEx dump requires separate **FM784** recovery
firmware; it must **not** be run on FM816. Do not bypass these
device-firmware protocol gates or use a random flash utility
while diagnosing this project.

## Validation status

- The new installer/client and offline host tests are review-only.
- Project RAM upload on physical FM816, onboard NOR journal
  integrity and any recovery of old flash slot contents remain
  **UNPROVEN** until the owner tests and reports results.
- If upload succeeds, it still cannot validate or repair flash LOAD.
- The software does not amend the FM816 firmware or its journal
  sectors. Timer5/LED and Beta141 display work remain completely
  independent and unchanged.

**Freeze flash writes and preserve the desktop song first.**

## Owner clarification — physical display showed FLASH SAVED

The owner explicitly confirmed **FLASH SAVED** appeared on FM-1_816
before power-off, not RAM SAVED. After reboot, on-device FLASH LOAD
reported **LOAD FAILED**. Companion 1.3.4's project RAM upload
subsequently returned hardware **INVALID** at COMMIT, and hardware
reports **NO VALID SNAPSHOT**.

This changes the investigation: bb789_save_result sets status 6
(FLASH SAVED) only after StageBE's NOR writer reports success. bbu_save
performs a readback CRC, writes the DONE marker and re-runs inspect()
on the committed slot before returning success. Thus FLASH SAVED
indicates a CRC-verified committed journal at save time, assuming
the linked FM816 path matches that source. It does not independently
prove persistence across power cycles or that BBP2 is restorable.

**Shared validator lead:** both on-device FLASH LOAD and BB72 USB
project COMMIT eventually invoke bb71_restore_snapshot (Stage D),
with strict musical-state and section guards. A record may pass BBP1
format/CRC yet fail musical-state validation, potentially explaining
both errors without assuming unrelated flash and USB hardware faults.
This is a hypothesis, not a confirmed root cause. A precise offline
replay of the owner's real .bboyproj against the linked FM816 Stage D
layout is needed. Flash LOAD can also fail earlier in bbu_load or BBP2
rehydration, so those paths remain in scope.

**Preservation:** Do not retry the upload or trigger on-device FLASH
SAVE while the prior committed journal might be recoverable. BB72 BEGIN
invalidates the old *volatile* snapshot, explaining NO VALID SNAPSHOT
after unsuccessful COMMIT; this does not prove NOR is erased. Keep the
original desktop project and a second Finder copy. No flash writes,
firmware update or journal erase during diagnosis.
