# FM-1 B-Boy — Stage L: verified full-flash backup

**No firmware update. No physical flash-write or erase commands.** This package contains only a Mac-side file verifier and tests. Keep your proven FM-1_783 and Companion v0.14.30 working.

## Why this gate exists

Stage K verified that 0x93000..0x97000 may overlap factory settings. The alternative 0x99000..0x9D000 lies within the manufacturer's VM settings allocation (0x97000..0xED000), so even apparently erased sectors are **not authorised** for custom projects. Community MC-1's write policy is specific to its own loader; it cannot establish stock M-UPGRADE behaviour.

## Obtain TWO independent full-flash backups (1,048,576 bytes each)

This is a **separate, optional, deliberate recovery-mode procedure**. Do not run it until you are comfortable with the equipment and tools. Our scripts do **not** access the FM-1 or put it into ROM mode.

- **Windows/Linux option:** the community [FM-1 Unbricker documentation](https://github.com/Quixotic7/MvaveFM1Unbricker/blob/main/UNBRICK-GUIDE.md) provides a read-only full-flash backup path. It uses a ROM-mode RAM loader; *choose BACKUP/READ only*, never `restore`, `repair-settings`, `erase`, `write` or chip erase. Read the full guide and confirm the connected device before proceeding. This recovery tooling is unofficial and not risk-free; entering ROM mode interrupts normal instrument use until you power-cycle.
- **macOS option:** the [FM-1 Transporter](https://github.com/kurogedelic/FM-1-transporter) supports a separate RP2040/RP2350 board attached to USB data lines for flash reads. It requires additional hardware/wiring; it is not the existing Companion USB cable workflow. Do not begin physical wiring without understanding the instructions.

**Important:** The first read is not proof of a reliable backup. Obtain two full-flash reads independently; keep both on your computer and backup media. Never email, publicly publish or upload the raw dumps to ChatGPT: they may contain personal recordings, projects and device settings. The verifier outputs a small summary only.

## Verify offline on your Mac

Place the separately obtained files at:

```
~/Documents/FM1 B-Boy/Full Flash Backup/flash-read-1.bin
~/Documents/FM1 B-Boy/Full Flash Backup/flash-read-2.bin
```

Then run the included script. With no files present, it creates an explanatory *WAITING* report without attempting any device operation. With both files present, the report verifies their complete byte equality, file sizes, occupancy of sensitive regions, and (if the pinned FM-1_783 package is available) the compiled/installed firmware range. A different boot head is reported but **never modified**.

If your verified backup files have different names, supply them explicitly:

```
python3 scripts/report-beta894-double-backup.py --first '/path/to/first.bin' --second '/path/to/second.bin'
```

Upload **only** the generated `hardware/ac791n/build/Beta894_FullFlash_Backup_Evidence.txt` for review. The report is not permission to write to the candidate region: next gates require a real ownership/migration decision and verified updater/recovery behaviour. Until then, retain Mac-saved `.bboyproj` as the durable project backup.
