# B-BOY Beta 1.2.2 — DX7 patch import into the complete Companion

Status (2026-11-04): **PHYSICAL HARDWARE VERIFIED for the first imported DX7 patch** on FM-1_811. The owner reported that Beta 1.2.2 Companion opened on macOS after preflight tests passed, the 8192-byte bank transfer completed with byte-exact NOR readback, and the custom patch played after reboot. A/B/C samples and other FM presets stayed intact by owner listening/functional checks. FM811 Sample A replacement had already been physically verified after a power cycle. Repeated successive DX7 imports, interrupted bank-write recovery and the other individual sample slots remain separate tests.

## What changed

The existing Bank Transfer tab in the complete Companion can now:
- Choose an authentic BK11 8 KiB Lean50 starting bank, either original fixture or a current-bank backup.
- Read a current custom DX7 bank from FM811 twice (read-only) and archive it on the Mac.
- Import Yamaha DX7 32-voice bulk .syx, one or two concatenated 4104-byte frames.
- Select a source voice and an existing mapped preset ID (128 positions, 50 voices).
- Generate a BK11 bank changing precisely that one voice; all other 49 voices and preset mappings are byte-identical.
- Upload with the existing FM811 0x04 transfer service, full backup, verification, physical confirmation and reboot.
- Block stale-base patch uploads before physical erase, to protect previously changed presets.

This is not a new firmware image, standalone Companion or UI redesign. The full
Beta 1.2.0 Companion remains unchanged and Beta 1.2.2 is installed as a clone.
The original Sound Vault is preserved; it can remain the source of .syx files.

## Mac preflight

Preserve all local changes before switching branches. From the repo:

~~~bash
git status --short --branch
git fetch origin
git switch -c feature/beta122-dx7-patch-import --track origin/feature/beta122-dx7-patch-import
python3 -m unittest discover -s tests/beta122 -v
python3 scripts/install_beta122_dx7_patches.py --check
~~~

Only if checks pass:

~~~bash
python3 scripts/install_beta122_dx7_patches.py --install
open "$HOME/Applications/B-Boy Companion Beta 1.2.2 DX7 Patches.app"
~~~

The installer expects the installed full app at
~/Applications/B-Boy Companion Beta 1.2.0.app. The check is read-only and the
installation leaves the old app untouched; it never accesses USB or firmware.

## First patch when the FM-1 has no custom DX7 NOR bank

1. Bank Transfer -> DX7 bank -> Find original Lean50 bank.
2. If it is not available in the checkout, generate the verified baseline offline:

~~~bash
python3 scripts/stagebk9_factory_free.py --source-only
python3 scripts/stagebk11_dx7_bank.py
~~~

The output is the BK11_Lean50_NOR_LAYOUT_FIXTURE_DO_NOT_FLASH.bin data image in
hardware/ac791n/build/stagebk11_dx7_offline/. The tool might require pinned
local build inputs. It is bank data, NOT a firmware image.
3. Or use Choose starting BK11 bank to select another VALID BK11 data image.
4. Import a Yamaha DX7 bulk .syx, select one source voice and a mapped target
   preset, then click Prepare selected DX7 patch (offline).
5. The prepared bank and manifest are saved in
   ~/Documents/FM1 B-Boy/DX7 Prepared Banks/.
6. Click the existing Back up existing DX7 bank & send new bank button.
   FM-1_811, stopped playback, HOME+SELECT and explicit confirmation are required.
7. After verified upload, reboot and check the new voice, other presets, A/B/C,
   project recall, and power-cycle persistence.

## Subsequent patches

Read current FM-1 DX7 bank (backup) before each new patch. This stores the
current actual NOR data under ~/Documents/FM1 B-Boy/Beta1.1.0_DX7_Backups/.
Prepare the next voice against that current bank. If the on-device bank differs
from the preparation base at transfer time, the client stops BEFORE erase.
No previously changed voice should silently revert.

## Limits and hazards

- Changing a single preset still sends a complete 8192-byte bank and requires a reboot.
- Only standard Yamaha DX7 32-voice bulk SysEx frames; not single-voice or
  proprietary library containers.
- The **first** DX7 physical NOR upload, readback and audible playback after reboot are hardware verified on FM811 (2026-11-04); repeated bank swaps and power-interruption recovery are **not yet verified**.
- Physical DX7 NOR 0xD9000..0xDAFFF overlaps stock Sloop storage;
  the user approved experimental B-BOY use, not vendor compatibility.
- Single-copy NOR programming cannot prevent loss of active custom bank
  if power fails mid-write. Preserve backups and the rollback firmware.
- Do not automatically write or erase the device from an offline preparation test.

Implementation: companion/bboy_dx7_patch_prep.py,
companion/bboy_beta122_banks.py, companion/beta122_dx7_swap.py,
scripts/install_beta122_dx7_patches.py, tests/beta122/.
