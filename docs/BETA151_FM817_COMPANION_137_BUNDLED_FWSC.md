# Beta151 — Full FM817 Companion 1.3.7: bundle the verified firmware reference

**Mac desktop app fix only. The physically installed, flicker-free FM817
firmware and all original sound backup libraries remain untouched.**

## Owner screenshot / actual failure

Owner's full Companion showed macOS/Python:

`[Errno 1] Operation not permitted: '/Users/frien/Documents/GitHub/fm1-pocket-sampler/hardware/ac791n/build/beta148_fm817_led_ui_trial/fwsc-d6b9f2ea38d4061d6c703129841b036af50c7f70017f826018e48864dcbd1b19/FM817_Beta148_LED_UI_OWNER_MANUAL_TRIAL_CANDIDATE.fwsc'`

This follows the successful Beta150 1.3.6 compatibility work and the
previous verified FM817 boot with no button LED flicker.

macOS can deny a Finder-launched signed application's attempt to read
`~/Documents` if it lacks that app's Files and Folders / Documents access.
The exact cause (TCC vs sandbox policy vs filesystem ACL) is not proven
from Errno 1 alone; the remedy avoids the entire protected developer path.

The original full Companion retained a critical **absolute development
directory dependency** in its drum workflow:

`bboy_beta127_workflow.FIRMWARE_CANDIDATES=(REPO_ROOT/.../Beta148.fwsc,)`

The full-profile restore planner also uses
`current.discover_firmware()` when *drum pads differ*, so a valid
archived FM816 profile can pass library validation and then trigger an
independent macOS Documents-folder permission error **without any device
firmware fault**.

## Exact engineering change

New branch `feature/fm817-companion-v137-bundled-fwsc`.
New offline installer `scripts/install_beta151_fm817_companion_v137.py`.

- Clones the user's **entire installed** Companion 1.3.6 into an
  independent **1.3.7** app, preserving all waveforms, library, recorder,
  ABC sample transfers, 50+10 DX7+Bass banks, 16 pads, profile backup,
  Before Restore, Quick Compare, Projects/BBP1 and Tk/CoreMIDI workers.
- The installer (running in owner Terminal, not the Finder-launched app)
  reads the previously reviewed 699,956-byte FM817 FWSC **once** from
  the local repo, or from an explicit `--firmware` override path.
- Requires exact SHA-256
  `d6b9f2ea38d4061d6c703129841b036af50c7f70017f826018e48864dcbd1b19`,
  UFW identity FM-1_817 and eight-member wrapper geometry.
- Copies those verified, unmodified bytes to
  `<new .app>/Contents/Resources/.../fm817_verified/FM817_Beta148_LED_UI_OWNER_MANUAL_TRIAL_CANDIDATE.fwsc`
  **before code-signing**. Actual runtime location is derived from the
  accompanying `bboy_beta127_workflow.py` module's `__file__`;
  no absolute `~/Documents/GitHub` path is used by default.
- The automatic drum plan and full-profile restore now find this
  immutable bundled firmware reference. The Advanced original drum
  panel's FWSC selection defaults to the same bundled path (a manually
  chosen file is still SHA verified).
- Both paths continue to call `bboy_beta126_drum_plan.firmware_plain`
  for the **existing exact FWSC SHA, bank geometry and JLFS CRC checks**.
  They must never silently accept an arbitrary firmware.
- Prior complete Companion 1.3.6 full-runtime compatibility audit is
  repeated before and after the new copy.
- Only two Python modules change; other inherited modules are checked
  byte-identical and the resource is independently rehashed after signing.
- Never overwrite the 1.3.4, 1.3.5 or 1.3.6 apps, FM817 firmware, sound
  backups, or developer build files. No hardware command is issued by
  either `--check` or `--install`.

The extra FWSC reference file is **not an instruction to flash firmware**.
It only lets Companion calculate the precise one-pad drum app-tail sectors
and verify the existing bank geometry.

## Mac commands — independent 1.3.7 preparation

The user must already have the complete, working **1.3.6** application
installed under `~/Applications`. If it is not installed, verify and
install it using the Beta150 instructions first.

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm817-companion-v137-bundled-fwsc

python3 -m unittest discover -s tests/beta124 -p 'test_beta151_fm817_companion_v137_bundled_fwsc.py' -q && \
python3 scripts/install_beta151_fm817_companion_v137.py --check
```

If the branch is already checked out, switch to it locally and
`git pull --ff-only origin feature/fm817-companion-v137-bundled-fwsc`.
Preserve any uncommitted files; never force reset.

If the installer **also** gets macOS Errno 1 in Terminal while opening
the source FWSC, first place an independently SHA-verified copy in a
folder Terminal can access, then run the same commands with:
`--firmware "/absolute/path/to/FM817_Beta148_LED_UI_OWNER_MANUAL_TRIAL_CANDIDATE.fwsc"`
There is no need to grant the entire app permanent Full Disk Access.

After `--check` PASS:

```bash
python3 scripts/install_beta151_fm817_companion_v137.py --install && \
python3 scripts/install_beta151_fm817_companion_v137.py --check && \
open "$HOME/Applications/B-Boy Companion Beta 1.3.7 FM817 Complete.app"
```

Before physical restore, close the old Companion instance to avoid
two processes sharing CoreMIDI. In new 1.3.7:

1. Read firmware ID `FM-1_817`.
2. Choose the *same* historical FM816 profile library. Open and
   SHA-verify its snapshots without migrating originals.
3. Run Quick Compare or Restore Profile preview read-only. A changed
   drum bank should be able to plan using the bundled FWSC **without**
   the protected Documents error.
4. Test only **one disposable A/B/C sample** with HOME+SELECT
   confirmation, backup and physical readback before bulk restoring.
5. On another error, do not retry an unfinished destructive write blindly;
   capture exact message and current stage.

## Verification and owner risk decision

Offline 8 focused Beta151 tests cover path discovery, exact FWSC hash and
length, wrapper identity, advanced drum path, original sound module
preservation and no device actions. **The owner's Mac still needs to
run the tests and `--check`.** No claimed physical sound-restore success
until the owner performs it.

Power-cut interruption stress testing remains explicitly deferred for
the reversible experimental FM817; normal sound transfer integrity,
backup and readback checks remain.
