# FM815 / Beta125 — full-flash recovery route before app-tail writes

**7 November 2026. Owner Mac report and new external tool review.**
Current installed physical FM-1_814 remains functional; static Kick01,
A/B/C and combined 50 DX7 + 10 Bass bank are working. No drum writer
is enabled, and FM815 remains **REVIEW_ONLY_DO_NOT_FLASH**.

## Actual BN25 hardware-image rehearsal result

Owner ran 95/95 Mac host tests and
\`python3 scripts/beta125_fm815_real_fwsc_pad_rehearsal.py --key 2\`
on the independently reviewed FM815 .fwsc (SHA
\`cfcb7d220af85241955b3ff475ecadbe1848c2e7b40c6075dc6275e2f2f968bd\`).

- One byte edit, physical pad 02 → internal voice 6.
- Final app.bin CRC16 and containing app_area CRC16 both preserved.
- Other 15 drum sounds unchanged, both BN25 metadata sectors valid.
- Raw physical encrypted sectors affected: 0x5A000, 0x5B000, 0x6B000.
- ALL THREE have 0→1 changes and require erase.
- **12/12 simulated intermediate COMPLETE-sector update states
  have invalid boot CRC**. Mid-sector interruption is not modelled.
- No device USB, NOR write or bootloader change was performed.

**Decision:** BN25 solves final-state CRC compensation, not atomic
updates. Do NOT add an in-place app-tail writer without validated
recovery, flash-write and encrypted-XIP discipline. The firmware's own
\`boot_recovery_requested()\` route is in app startup source and must
not be treated as an independent bootloader recovery guarantee if
boot validation rejects app.bin before the app executes.

## Potential recovery tooling: third-party M-Flasher

Found an external, FM-1-specific project not previously integrated
in this GitHub branch:

- **M-Flasher v0.9.3** published Nov 7 2026:
  https://github.com/jvitkauskas/m-flasher/releases/tag/v0.9.3
- Mac distribution \`M-Flasher-0.9.3-macos.dmg\`,
  publisher GitHub asset SHA-256:
  \`74b4e3ff905aceac3210f182a5edf8aaaf9e1ea564e29330382275c905e08c7a\`.
- Official project usage:
  https://github.com/jvitkauskas/m-flasher/blob/main/docs/usage.md
- Safety details:
  https://github.com/jvitkauskas/m-flasher/blob/main/docs/safety.md
- **m-bootloader v2.2 (OPTIONAL, NOT AUTHORISED FOR INSTALLATION)**:
  https://github.com/jvitkauskas/m-bootloader/releases/tag/v2.2

M-Flasher is unofficial (not affiliated with M-VAVE or JieLi). Its
documentation says it uses the AC791N mask ROM USB download mode,
can independently back up the entire 1 MiB raw NOR, reports chip
identity and has a flash map. The backup action is read-only; its
**Restore, Firmware and Bootloader** actions are destructive and
outside current scope. On macOS the unsigned app requires user
approval and uses an administrator helper to claim the USB mass
storage device. Review the trust implications before installing it.

M-Flasher documents an existing Felucca USB-MIDI **DOWNLOAD MODE**
button that enters the chip's ROM mode without flashing. It restarts
the device; expect playback to stop and USB MIDI to disconnect until
exiting download mode. It may also enter download mode via a Felucca
physical key chord. DO NOT use any command to write NOR.

The optional m-bootloader advertises REC-at-power-on download mode,
PLAY-at-power-on recovery menu, and bootloader-managed CRC recovery
when app is invalid. Its installation **replaces 16 KiB of factory
bootloader**, can affect configuration/updaters and has known
new-UCUN-flash compatibility warnings. DO NOT install it now.
The alternative bootloader is research evidence, NOT evidence this
owner's FM814 is already recoverable after any power loss.

The M-Flasher developer's documentation says newer FM-1 units can
have UCUN flash JEDEC \`0xB36014\` vs Puya \`0x856014\`. The owner
device's current chip ID is **unknown**. Read the device CHIP ID
in M-Flasher before considering any non-read-only action.

## Concrete next Mac milestone — backup only, no bootloader install

1. Retain physical FM814 and existing four-bank NOR archive; close
   Companion/DAW apps holding the Felucca MIDI port.
2. If the user chooses to trust/run M-Flasher, download the specific
   official Mac release from the author's GitHub URL and verify the
   *downloaded* DMG using:
   \`shasum -a 256 ~/Downloads/M-Flasher-0.9.3-macos.dmg\`
   (must match publisher SHA above).
3. Launch the app, observe the FM-1 **FLASH CHIP / JEDEC ID** in its
   information screen. Enter DOWNLOAD MODE through its documented
   interface if required; this is a device restart, NOT NOR erase.
4. Use ONLY **Back up the whole flash**, twice as TWO separate
   1 MiB raw image files. Keep both files, backup manifests and the
   prior firmware/bank rollback archive off the Git working tree.
   Do not use Restore, Install firmware, Install m-bootloader or Wipe.
5. Return to the original FM814 by exiting download mode/power cycling.
   Confirm normal display, custom Kick01 and A/B/C/DX7/Bass still work.
6. To independently verify both physical raw files, pull this branch
   and run the new **offline** verifier with the actual two .bin paths:

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap

python3 scripts/beta125_verify_raw_nor_double_backup.py \
  --first "/actual/path/to/first-full-flash.bin" \
  --second "/actual/path/to/second-full-flash.bin"
\`\`\`

The read-only verifier checks full 1 MiB geometry, byte-exact file
equality, *encrypted physical NOR* BBD1 parity with exact
owner-confirmed FM814 .fwsc, physical decoded JLFS app/app_area CRC16,
two native \`FM-1_814\` identity strings, and all 16 BBD1 voice CRCs.
It hashes the raw A/B/C, DX7/Bass and project ranges for reference.
It does **NOT** assert that separate A/B/C+DX7 sound contents match
their backed-up .ulaw and BBS1 hashes; keep those receipts. It does
**NOT** prove an independent bootloader path after a physically
interrupted app-area write.

A passing double-backup audit materially improves recovery readiness
and lets us choose a specific next development strategy. It is NOT
permission to install m-bootloader, flash FM815 or write BBD1.

## Live-swap architecture choice still open

The documented 1 MiB NOR has no certified independent 56-sector drum
pool; the app-tail is boot-CRC protected. Options remain:

- **Independently owned copy-on-write per-pad override area outside
  app.bin:** preferred if a future read-only flash ownership analysis
  plus migration consent establish space. Don't use OEM USR/VM solely
  because it reads as FF.
- **Existing app-tail BN25 with a genuinely independent, tested
  bootloader recovery path:** possible experimental direction with
  explicit risk and consent after real device chip identification,
  full image backup and reboot recovery validation. Final CRC neutral
  is not enough.
- **Owner-directed M-UPGRADE full-image replacement plus batch sound
  restore:** working practical fallback, not a live pad swap.

No user NOR or firmware write permission is granted by this document.
