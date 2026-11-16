# Beta150 — FM817 Complete Companion 1.3.6: Whole-app compatibility audit

**Owner directive 14 November 2026:** stop shipping isolated FM817
identity fixes that leave the rest of the complete desktop Companion broken.
Audit all the inherited functionality and keep the working flicker-free
FM817 firmware unchanged.

## Failure explained — screenshot

Owner selected their previously used sound-profile backup folder in the
new Companion 1.3.5. The UI displayed:

> STOP B-BOY sound backup: folder is not an FM816 sound-profile library

The actual source defect is in
`companion/bboy_beta129_profiles.py` (inherited by the installed app):

`library()` checked `info.get("device_identity")==IDENTITY`.

Companion 1.3.5 changed `IDENTITY` to FM-1_817 but **did not change the
library marker reader**. Existing, fully valid FM816 libraries therefore
fail *before* the app can inspect `profiles/` or the individual SHA-verified
backups. This is a **host compatibility bug** and not a damaged backup,
bad firmware or flash power-cut failure.

Beta150 changes exactly that read-only compatibility check to accept
original `FM-1_816` or current `FM-1_817`. It leaves the marker
**unchanged**. New snapshots keep the exact live FM817 identity; old
snapshots retain their original FM816 identity and per-file hashes.

## Audit coverage and actual changes

| Area | Compatibility check/result in 1.3.6 |
|---|---|
| Full application/Crate UI | Clone the complete installed 1.3.5 application; do not replace it with a small lab |
| USB and MIDI | Retain both worker-thread Tk port refreshes and shared locked RtMidi enumeration |
| A/B/C audio | Preserve editor, WAV/µ-law import, FM817 0x03 physical writers, per-slot confirmed replacement and readback |
| A/B/C batch restore | Assert existing three-slot UI/physical sender still present in installed runtime |
| DX7 and Bass | Preserve 50+10 BK11/BBS1 content, 0x04 writer, archive restore, fix FM812-era Bass UI labels |
| Drum samples | Retain current WAV editor, 16 numbered pads, exact FM817 FWSC hash, app-tail sector planning and receipts |
| Advanced drum lab | Retarget separate older physical-write lab consent to FM817; keep its offline planner and safety gates |
| Backup library | Accept genuine FM816 and FM817 markers without altering or migrating the folder |
| Historical snapshots | Read the existing immutable FM816 profile schema/manifest + file SHA-256 + encrypted/decrypted drum verification |
| Live backups | Newly captured profiles require live FM817 and carry FM817 identity |
| Quick Compare | Reuses the inherited FM817 read-only physical comparisons, including old verified snapshot validation |
| Restore Profile | UI and controller share FM817 consent; old verified FM816 profile is input only; live FM817 identity and exact bank hash remain required |
| Portable export | Keep legacy audio format marker `FM816-RAW-SAMPLE-ULAW-76800` for historical file validation |
| Portable compatibility | Report the **FM817** target device with the exact reviewed firmware SHA; preserve the old protocol ABI string because the protocol is unchanged |
| Projects | Check the firmware-neutral 0x10/0x11 BBP1 downloader and FM817-gated RAM uploader both remain linked in the full app |
| Recording, storage, DX7 tools, legacy | Preserve all unaffected original runtime files byte-for-byte, audit syntax of all Python modules |
| Firmware | **None changed.** Owner-confirmed LEDs still flicker-free |

**Static compatibility audit:** new installer
`scripts/install_beta150_fm817_companion_v136.py` enumerates every
`*.py` module in the *actual installed full app*, runs AST syntax checks,
verifies at least 40 modules and required active modules, checks the
critical **FM817-only live identity gates**, cross-checks drum UI/main
writer consent and binary/firmware hash policy, and checks the full
historical library and project/ABC/DX7 routes. The scan reports every
functional area with an explicit PASS.

Existing older legacy code and historical format identifiers are
NOT blindly changed into FM817: many refer to obsolete firmware
protocols and must remain isolated; mass replacement would create
false compatibility and could corrupt data. This audit checks the
**active** current Companion paths separately from archival support.

## Source changes

- `scripts/install_beta150_fm817_companion_v136.py`: clones the
  owner-installed complete 1.3.5 app to an independent signed
  `~/Applications/B-Boy Companion Beta 1.3.6 FM817 Complete.app`.
  An original app or backup is **never overwritten**.
- `tests/beta124/test_beta150_fm817_companion_v136_full_compat.py`:
  offline tests include invoking the **real patched library parser**
  against a temporary FM816 marker (and FM817 marker) and rejecting
  unfamiliar identities, plus drum/Bass/archive/Projects/portable/UI
  compatibility and no-device-action tests.

## Owner Mac first preflight — one real Bank Transfer compatibility gap found

Owner ran the initial Beta150 test suite on 14 November 2026 after
switching to the complete-compat branch. **13/14 passed, one failed**:

`test_both_gui_midi_refreshes_and_project_bbP1_ram_writer_preserved`
asserted that the patched Bank Transfer tab included `FM-1_817`, but
the source still advertised `FM-1_811` in legacy UI captions, sample
transfer warnings and DX7 transfer warnings.

Root cause: the previous Beta149 1.3.5 installer mistakenly put
`src.replace("FM-1_811",NEW_ID)` inside the `bboy_usb.py` helper
branch, not the `bboy_beta120_banks.py` GUI branch.
The original repository Bank Transfer source preserved these strings
and the Beta150 previous patch only replaced bare `FM811` /
`FM-1_816`. This was a **real uncovered UI compatibility issue**,
not corrupted user sound data or an on-device failure.

**Corrected in the new Beta150 1.3.6 branch:** explicitly replace old
`FM-1_811` UI identity captions with `FM-1_817` in Bank Transfer;
update obsolete FM808/review-candidate messages; verify its existing
worker-thread Tk/CoreMIDI refresh is retained. Add a *post-install*
whole-app gate refusing surviving `FM-1_811` or `FM-1_816`
in the Bank Transfer tab. Add a focused regression against the
actual original repository Bank Transfer source, increasing the
Beta150 suite from 14 to **15** tests.

The owner's `--check` did **not run** because the shell correctly
stopped on the test failure. The corrected source/tests must now be
pulled and run; do not assume they have passed without a new owner Mac
result. No firmware, sound, USB or NOR writes occurred.

## Owner Mac second check — inherited Projects UI already compliant

After the Bank Transfer fix, owner ran **15/15 Beta150 focused tests PASS**.
The separate full installed-app `--check` then stopped:

```text
STOP FM817 Companion full compatibility:
full compatibility patch did not affect bboy_projectui.py
```

This was **another false-positive no-op guard**, not a missing project
upload/backup function or a failing firmware connection. The actual
installed full 1.3.5 Projects module had already received its FM817 UI
labels in the previous complete Companion chain, so the Beta150 patch's
historical FM751/752 label replacements had no work left to do. The
old Beta150 guard incorrectly demanded that *every* UI module must
change textual bytes even when already compatible.

Fixed in the **same Beta150 branch**: previously compliant
label-only GUI files (Projects, Bank Transfer, Bass and restore/backup
presentation) may remain byte-identical. The true project safety
invariants are now explicitly checked on both the patched UI source
and the installed runtime: FM817 project capability, read-only
`future_project_backup.get_from_device`, live FM817-gated
`fm816_ram_restore.send_to_device`, and the existing background
MIDI port refresh/queue. Transfer protocol, CRC, firmware hashes,
backup schema, and exact `FM-1_817` live identity restrictions are
unchanged.

Two additional regressions include an already-correct Projects UI
being patched twice with identical output, and rejection when
either its backup or Tk-worker path disappears. Tests grow from
15 to **17**. The new 17-test suite and installed-runtime
`--check` are **not yet owner-Mac verified**; rerun both before
installing the independent 1.3.6 app.

No device/MIDI/NOR write and no backup migration occurred.

## Owner Mac third audit — 17/17 PASS, remaining historical Projects labels

On 14 November 2026, owner reran the **17-test** suite: all PASS.
The installed-app `--check` progressed further but stopped at:

```text
STOP FM817 Companion full compatibility:
project UI still advertises unsupported firmware identities
```

The previous change correctly allowed *already-updated* Projects modules
to be no-ops, but its label normalisation still relied on **three exact
historic FM751/752 sentences**. The real installed Companion has been
modified by many incremental installer generations; any **additional or
differently worded** FM-1_751 / FM-1_752 string caused this guard to fail.

Fixed in the same Beta150 branch:

- The Project Sync compatibility patch now scans **Python string
  literal tokens** and retags any remaining deprecated display
  `FM-1_751` / `FM-1_752` labels to the actual FM-1_817 firmware.
  Comments, code identifiers, import statements, filenames and the
  project's physical transfer functions are not wholesale rewritten.
- A legacy identity used in a Python `Compare` expression is a
  **hard STOP**, since changing it would be a behaviour/transport
  modification rather than a safe presentation fix.
- Source AST reparsing, preserved
  `future_project_backup.get_from_device`,
  `fm816_ram_restore.send_to_device`, and Tk-safe MIDI background
  worker/queue checks remain mandatory.
- The remaining-old-label diagnostic now lists bounded actual source
  line numbers rather than only saying the Projects screen is wrong.
- The `--check` pass first gathers **all independently failing
  installed Python module patches** into one bounded read-only error
  report, instead of stopping at the first module. It does not
  modify the installed app.
- Added three further offline tests for unanticipated installed-only
  Projects help strings, rejection of old identity comparisons, and
  multi-error collection without modifying any originals. The
  Beta150 targeted suite now has **20 tests**.

The **20-test** suite and installed-runtime check have not yet
run on the owner's Mac. This is not a verified installation or
hardware-restore result. Keep the existing FM817 firmware and all
historic backup libraries intact.

## Mac commands: first VERIFY, then install new full app

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm817-companion-v136-complete-compat

python3 -m unittest discover -s tests/beta124 -p 'test_beta150_fm817_companion_v136_full_compat.py' -q && \
python3 scripts/install_beta150_fm817_companion_v136.py --check
```

Use `git switch feature/fm817-companion-v136-complete-compat` and
`git pull --ff-only origin feature/fm817-companion-v136-complete-compat`
if the branch already exists locally; preserve uncommitted work.
Do not proceed on any STOP or test failure. The check is **offline**,
no USB/MIDI/NOR/firmware/device writes.

After successful tests + full app check:

```bash
python3 scripts/install_beta150_fm817_companion_v136.py --install
python3 scripts/install_beta150_fm817_companion_v136.py --check
open "$HOME/Applications/B-Boy Companion Beta 1.3.6 FM817 Complete.app"
```

This installs only the separate Mac Companion. Existing 1.3.4 and
1.3.5 versions, all backups and FM817 firmware remain unchanged.

## First integrated owner test

1. Close previous Companion apps. Open **1.3.6**, refresh MIDI ports,
   and read-only probe device ID: expect **FM-1_817** without a Tk crash.
2. In Restore Sounds, choose the **same existing FM816 profile library**
   that previously showed the popup. Selecting it must work and show
   the old profiles with no source marker rewrite. Test the nested
   `profiles/Main/` folder as well if relevant.
3. Open/view a backup first. Run Quick Compare (read-only). Existing
   old-profile archives should be accepted and independently hash-checked.
4. If you have only a historical A+B+C+DX7 four-bank backup rather than
   a `.bboy-profile-library.json` folder, use the existing **Open
   verified four-bank backup folder** action; the two file formats are
   distinct and should not be conflated.
5. After those checks, restore **one disposable A/B/C sample first**,
   with original HOME+SELECT and byte-exact readback. Only then proceed
   to a full profile restore with its Before Restore physical backup.
6. Test Bass, drum and BBP1 Projects menus *without writing*, then test
   physical writes with backup+confirmation individually.

The uploaded Python 3.13 Tk/RtMidi SIGABRT prompted the separate 1.3.5
background USB fix, which 1.3.6 inherits; that mitigation still needs
physical-owner confirmation. Do not blindly repeat a partially finished
transfer after a crash.

Power-cut stress fault injection remains explicitly **deferred** for
this reversible development trial. No new firmware flash is requested.
The firmware BAR-shrink/DOUBLE project-save defect is separate and
unfixed here.

**Verification status:** static fixes and tests in GitHub; the new
1.3.6 audit and physical integration checks have NOT yet been run on
the owner's Mac. Do not represent the interface as hardware-tested yet.
