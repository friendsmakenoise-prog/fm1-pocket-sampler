# Beta 1.3.0 — Restore Complete Profile (FM816 only)

**11 November 2026.** User-confirmed backup foundation: physical FM816-to-Mac reads succeeded; Main has TWO validated A/B/C + DX7/Bass + DRUMS snapshots and Main2 a separate verified snapshot. Folder selection and browser bugs were fixed in complete 1.2.9.2. The new goal is straightforward, guarded restoration.

## New full Companion workflow

Inside the existing Restore Sounds page:
- **Check profile differences (read-only)**: select an existing snapshot using View Backups > Use selected backup for Restore Sounds. The UI independently verifies SHA-256 files, double-reads the current connected FM816 A/B/C, DX7+Bass and all 56 raw 4KiB encrypted drum sectors, and displays exactly which components differ.
- **Restore Profile**: performs the same live readback preflight, then asks for explicit approval listing the changed sample slots, DX7+Bass and drum pads. Merely selecting or previewing a profile NEVER writes to NOR.
- **Before any destructive operation**: creates a NEW complete, dated **Before Restore** profile snapshot from the ACTUAL running FM-1, with full physical double-read and local file verification.
- Writes ONLY changed A/B/C slots, DX7+Bass bank and physical drum pads. Keeps original on-device HOME+SELECT for each independent transfer, source raw NOR backup, firmware CRC, and byte-exact post-write readback.
- On ANY failure stops immediately, preserving previous-state backup and reporting exactly which components completed; no automatic retry after partial NOR writes. All unchanged components are skipped. The selected source profile stays immutable.

## Exact firmware compatibility requirements

This release is limited to the independently audited **FM-1_816**. For drums, the source FM816 FWSC must match the exact SHA256 pinned in the existing planner, and the actual current 229,376-byte BBD1/BN25 drum bank must preserve BOTH original JLFS app and area CRC16 values when mounted back into that firmware. Every needed one-pad restoration transition is preplanned OFFLINE; per-pad physical sector ownership and intermediate boot CRC neutrality are checked before ANY physical write.

No arbitrary raw BBD1 upload, unapproved firmware image, label-only drum rewrite, or source/geometry mismatch can bypass that gate. A future different firmware revision needs its OWN compatible audited FWSC/restore procedure; same version family alone is insufficient.

Old protected A/B/C and DX7+Bass physical writers were still host-pinned to FM-1_811. Two separately named FM816-only restore sender copies have been committed. The installer tests that each differs from the original complete sender by EXACTLY ONE identity constant; all original backup/erase/CRC/physical readback and device button checks remain unchanged. The current 1.2.9.2 working app and its original sound sender modules remain untouched.

IMPORTANT: app-tail drum writes are NOT power-loss atomic; an interrupted write can prevent the instrument from booting and independent corrupt-app recovery is still unproven. Restoration of a complete profile is not one all-or-nothing transaction. No claimed physical complete-profile restore result exists yet: host tests only. Projects/song state are backed up separately; stock firmware without supported readback cannot be presumed to support pre-upgrade backup.

## New files

- companion/bboy_beta130_restore_profile.py — exact source physical verification, preflight, full previous-state backup, selective guarded send, fail-closed partial result.
- companion/bboy_beta130_restore_ui.py — UI Restore Profile and Check profile differences with background worker, explicit approval, physical HOME+SELECT per write and status.
- companion/bboy_beta130_fm816_sample_restore.py — original protected sample sender identity-pinned to 816.
- companion/bboy_beta130_fm816_dx7_restore.py — original protected DX7 sender identity-pinned to 816.
- scripts/install_beta130_restore_profiles_companion.py — separate full Mac app clone installer and byte-exact preservation check for all original modules.
- tests/beta124/test_beta130_restore_profile.py — synthetic two-pad FM816 BN25 restore, only-changed plan, previous-state snapshot-before-write, partial-stop, exact-identity sender parity and clone preservation.

## Mac install — app only, no MIDI or NOR operations

Run after GitHub CI reports success for the current branch:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short --branch
    git pull --ff-only origin feature/beta124-drum-swap
    python3 -m unittest discover -s tests/beta124 -v
    python3 scripts/install_beta130_restore_profiles_companion.py --check
    python3 scripts/install_beta130_restore_profiles_companion.py --install
    python3 scripts/install_beta130_restore_profiles_companion.py --check
    open "$HOME/Applications/B-Boy Companion Beta 1.3.0 Restore Profiles FM816.app"

The installer clones the COMPLETE installed B-Boy Companion Beta 1.2.9.2 Profiles FM816.app into a NEW separate 1.3.0 app with a distinct bundle ID. No original FM816 firmware, backups, physical drums or older Companion apps are modified.

## FIRST OWNER TRIAL: READ-ONLY ONLY

1. Open 1.3.0, connect the existing FM816 (Felucca), stop playback and go HOME.
2. Select the existing ~/Documents/B-Boy Backups library, choose Main, View Backups, select one verified snapshot and click Use selected backup for Restore Sounds.
3. Click **Check profile differences (read-only)**. This double-reads actual device sounds, checks the exact saved profile, and displays the affected A/B/C slots, DX7+Bass and any drum pads. Do not press Restore yet.
4. Check the status summary and rest of the full Companion tabs. Any missing exact pinned FM816 FWSC or incompatible drum bank should cause STOP without writing.
5. Only after reviewing the read-only results, plan a separate owner-approved physical restore trial on a suitable changed bank. Keep USB/power connected, allow HOME+SELECT for each changed component, power-cycle and audition only after verified completion.

Physical restore has **NOT** been proven on the owner's hardware yet, and elapsed transfer times have NOT been measured. No hardware firmware changes or new M-UPGRADE build in this release.

## Follow-up

Hardware-test one changed A/B/C restore and a DX7+Bass restore first, then a two-pad sequential drum restore after explicit compatibility checks. Eventually collapse the redundant old Restore buttons into one unified task once all original firmware services are proven live.