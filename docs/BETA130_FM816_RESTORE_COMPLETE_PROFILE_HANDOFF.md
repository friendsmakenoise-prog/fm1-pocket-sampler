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
## 11 November 2026 — Installer-only fix after first owner Mac preflight

Owner ran 196/196 Python host tests successfully but all three
`install_beta130_restore_profiles_companion.py` invocations stopped:
`original 811 identity field not pinned uniquely`.
No 1.3.0 app was created. This was NOT a USB/NOR/firmware issue and
1.2.9.2 + saved sound backups remain untouched.

**Root cause**: the 1.3.0 installer compared the FM816 sender forks
against the historical beta100 and beta110 modules inside the user's
installed full 1.2.9.2 app, demanding an exact legacy FM811 constant
assignment spelling. Historical app copies are not guaranteed to use
the current repo source assignment layout; this was an unnecessarily
strict *source identity audit of the old installed app*. It does NOT
mean the new restore sender's firmware identity gate should be removed.

**Correction**: the two new FM816 sender forks are now audited ONLY
against the canonical, reviewed `companion/beta100_sample_swap.py`
and `companion/beta110_dx7_swap.py` in this GitHub checkout, with
exact one-constant FM811→FM816 parity. Every original installed Mac
Companion module (including its historical old senders) still remains
byte-identical after cloning; no source modifications or weakening of
current firmware/physical transfer protections are allowed.

Two added host tests:
1. Simulate a previously installed full Companion whose old sender
   constant spells the identity differently and even refers to
   FM816; verify installer succeeds by using audited canonical repo
   source for the NEW forks and preserves every old app module byte.
2. Confirm any change to the new FM816 fork beyond the one pinned
   IDENTITY constant is still rejected.

**198/198 tests PASS**, GitHub Actions
`43105730886`, commit `c5185f3395`; Mac installation is still
pending owner rerun.

Corrected Mac commands, executed in order. Use `&&` to prevent
repeating the failed install/open action after a STOP:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git pull --ff-only origin feature/beta124-drum-swap
    python3 scripts/install_beta130_restore_profiles_companion.py --check &&
    python3 scripts/install_beta130_restore_profiles_companion.py --install &&
    python3 scripts/install_beta130_restore_profiles_companion.py --check &&
    open "$HOME/Applications/B-Boy Companion Beta 1.3.0 Restore Profiles FM816.app"

First real device test remains `Check profile differences (read-only)`,
NOT physical Restore Profile.
