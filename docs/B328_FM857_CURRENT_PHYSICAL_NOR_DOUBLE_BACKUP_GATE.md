# B328 — current physical FM857 full-NOR backup gate (READ ONLY)

**28 December 2026. Hardware firmware remains FM857. DO NOT flash B327 / FM858 yet.**

This is the first *physical* recovery evidence that the existing two accepted Complete Project archives cannot provide. The independent B317/B327 firmware wrappers were assembled against a **saved** FM857 firmware file, not the actual current 1 MiB NOR image with the user's custom sounds, firmware boot area, calibration and project journal.

## Existing accepted data, still safe

- Two Complete Project FM857 captures (24 December 2026, generation 40) match at the song, A/B/C, DX7/Bass and decrypted/encrypted 16-pad drums: both ZIP CRCs and every component SHA256 passed.
- Historical exact saved FM857 FWSC SHA `dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2`, recoverable from original accepted B317 ZIP SHA `ae46fa6a1023eff0420dd4070ce8709cdb5670175b4363454802526c56124ae5`.
- New B327 FM858 candidate SHA `038e0745b1d79bd58b29fd1f0613812125fef612e0a16752d6cc11154f7465a4`, **REVIEW ONLY**. Physical restore/rollback remains untested.
- M-Flasher developer's current documentation describes **v0.13.0 (20 December 2026)** with signed/notarised macOS distribution and a read-only backup action. Upstream is unaffiliated with M-VAVE or JieLi. Current official docs: https://jvitkauskas.github.io/m-apps/flasher/guide/ ; https://jvitkauskas.github.io/m-apps/flasher/ .
- The earlier project already used the `scripts/beta125_verify_raw_nor_double_backup.py` architecture in the FM814 era. B328 adapts it **to current FM857**, preserving original source checksum and current custom bank differences rather than treating a *saved firmware bank* as the live one.

## Owner GUI-only acquisition — backup, NO writing

1. Keep both original `.bboyproj` backups, B317 and B327 review ZIPs safe. Close applications using FM-1 MIDI (including any connected Web Companion MIDI session) and stop music playback. You do **not** need to uninstall or restart the existing Companion server on localhost:8765.
2. Download the official M-Flasher from the developer page above if you trust it. The latest observed release was 0.13.0. The Mac app requests administrative/removable-device access to talk to USB download mode; verify publisher and source before granting it.
3. With FM857 still running, connect the FM-1 via a USB data cable directly. In M-Flasher use **DOWNLOAD MODE** (or **CHOOSE ITS MIDI PORT** if firmware isn't detected), then confirm **USB CONNECTED · DOWNLOAD MODE**, model FM-1 and firmware. Entering download mode **restarts the unit, stops playback and disconnects the regular MIDI interface**. Record the shown **FLASH CHIP / JEDEC ID** and firmware/model details; do not assume the older Puya vs newer UCUN chip.
4. Select **BACKUP FULL FLASH**, then **SAVE FULL BACKUP** with a distinct filename, e.g. `FM857_FULL_NOR_1.bin`; preserve its matching `.json` unchanged.
5. Exit/disconnect/reconnect the device to establish a *new readback session*, again use **BACKUP FULL FLASH** and **SAVE FULL BACKUP** under a different name, e.g. `FM857_FULL_NOR_2.bin`, retaining that second matching `.json`. Do not create a second file by copying the first. Each raw `.bin` should be **1,048,576 bytes**. Reboot normally to FM857 after acquisition and verify ordinary sound playback/Companion still work.
6. **Do not click** FLASH FIRMWARE, REVIEW & FLASH, WRITE SECTORS, RESTORE FULL FLASH, FLASH BOOTLOADER, install m-bootloader, erase or wipe. These are outside the B328 scope. If anything is uncertain, STOP; the existing firmware and backups are already safe.

## One offline source-pinned Mac verification

After two actual, separately saved full-chip `.bin` captures, with the original B317 review ZIP still in `hardware/ac791n/build` or `~/Downloads`, run:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b328-physical-nor-double-readback-gate 2>/dev/null || git switch --track origin/feature/b328-physical-nor-double-readback-gate
git pull --ff-only origin feature/b328-physical-nor-double-readback-gate

python3 scripts/beta328_fm857_full_nor_backup_audit.py \
  --first "/ACTUAL/FOLDER/FM857_FULL_NOR_1.bin" \
  --second "/ACTUAL/FOLDER/FM857_FULL_NOR_2.bin"
```

Replace placeholder filenames with actual paths (drag the files into Terminal to paste their paths). If the B317 ZIP isn't auto-found, supply `--b317-zip "/path/to/B317_HEX_TIMER_COMPACT_FM858_FWSC_REVIEW_ONLY.zip"`.

**Optional stronger drum comparison:** add `--complete-project "/path/to/Latesttest2 - Complete - 59cb24681ed84e02.bboyproj"` to match **both the decrypted 229,376-byte BBD1 drum kit and the encrypted 56-sector flash bytes** against the accepted Complete Project. The optional archive must have one of the two exact approved owner SHA256s. This does not claim A/B/C raw NOR decoding is already fully proven.

**Output:** `B328_FM857_PHYSICAL_DOUBLE_NOR_READ_ONLY_AUDIT.json` (created only if it did not already exist). The program never writes the raw backups or sends any MIDI/USB command; it reads local files, compares them byte-for-byte, validates physical JLFS headers, app/area CRC16s, the two on-chip `FM-1_857` program markers, exact original firmware executable and the encrypted/decrypted 16-pad drums if a Complete Project is supplied. It also hashes boot, journal and sound regions for later recovery.

The two `.bin` plus matching `.json` are **whole-device private recovery images** that may include calibration/device identifiers; keep them in two safe locations. **Upload only the B328 audit JSON first**, plus a screenshot or typed FLASH CHIP/JEDEC ID and model/firmware. There is no need to upload private raw NOR images unless an unexpected HOLD requires more investigation and the owner explicitly chooses to share them.

## Independently exercised offline checks before hardware action

Using the actual accepted B317 FM857 FWSC as a simulated 1MiB encrypted physical NOR, plus a separate synthetic flash assembled from the accepted owner's current 16-pad BBD1 and actual encrypted raw drum capture, **7/7 Python host tests PASSED**:

- Real original FWSC's chip-sized encrypted image decodes to seven genuine JLFS rows with matching header/app/area CRCs, original installed FM857 executable markers and exactly the expected 185,180B app source.
- Two mismatched 1MiB captures and truncated captures are refused.
- Corruption of encrypted application triggers a JLFS CRC rejection.
- An unknown modified FM857 application with *correctly recomputed* JLFS CRCs is correctly classified **HOLD**, never a false trial PASS.
- The decoded real owner BBD1 drums, once inserted into the synthetic original FM857 NOR and CRCs recomputed, **encrypt exactly to the 229,376 bytes physically read through Companion** in the 24 December backup, with both comparison flags true.
- A mismatched raw drum sector triggers HOLD even when its decoded image appears to match.
- Symlinks, same file/hardlink and overwrite of an existing audit receipt are refused.

This synthetic test **is not** the current physical unit readback, USB duplicate-read provenance, sound performance timing, actual restore or independent bootloader recovery. No private owner sample/drum audio is committed to GitHub. Generic public CI will perform source tests and skip unavailable SHA-pinned owner inputs rather than falsely claim physical acceptance.

**B328 is a safe NEXT ACTION gate, not permission to flash B327.** We still need an explicit, separately approved hardware trial and credible actual rollback/restore plan, followed by matched Sample C active/muted TOT/MIX/LATE/FLIP + C0HX measurements to move CPU0/CPU1 symbiosis forward.
