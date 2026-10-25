# FM-1 B-Boy Beta 8.9.5 / FM-1_784 — Stage M read-only diagnostic

## What it is

A **candidate SOURCE-ONLY / REVIEW BUILD** of the already-verified FM-1_783, changing only the disabled Stage G diagnostic to a **full 1 MiB SPI NOR read-only service**. This is a temporary instrument diagnostic so that a Mac can obtain two independent matching flash reads over the existing USB MIDI link. The firmware is **not installed by any command in this ZIP**.

**Do not install FM-1_784 until its complete built FWSC, linked ELF and protection/resource reports have been independently checked.** FM-1_783 is the working recovery baseline. Companion 0.14.30 only supports that baseline; Stage M diagnostic is a temporary test build, not a replacement performance firmware. It is not a persistence writer and never allocates or erases project sectors.

## Why the separate diagnostic is necessary

- Stage G read `0x93000..0x97000` only, 32 bytes per message, tested in the historical FM-1_750.
- FM-1_783's `bb71g_gap_service()` is disabled (`BBOY_PERFORMANCE_GAP_READ_DISABLED=1`). It still includes the necessary flash driver read primitive and USB framing.
- This candidate enables it using a new opcode `0x06` / reply `0x46`, covers the entire physical `0x00000..0xFFFFF` range, and **refuses actual reads unless the instrument is on its own USB RECOVERY screen** (boot holding OCT DOWN). This is *application* recovery, **not** `WL82 UBOOT1.00` ROM mode.
- Reads are 32 bytes each; total 32,768 requests per pass. Host verifies reply length, nonce, page, chunk, checksum, nibble range and `flash_ok` before accepting any bytes. It collects two independent complete reads and saves files only if they match.
- The ordinary OTA flash **erase/program** allowlist `0xE0000..0xE5000` remains unchanged. Stock M-UPGRADE support is retained. No new write primitive exists in the diagnostic code.
- The **normal application** FM-1_783 remains byte-for-byte intact in your Mac's existing `.fwsc` and `.bboyproj` recovery files.

## Install the SOURCE patch and run the OFFLINE review build

In **macOS Terminal** on the normal repo (NOT Ubuntu):

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta895_FM784_FullFlash_Diagnostic_SOURCE_ONLY.zip
python3 -m unittest discover -s tests -p 'test_beta895_fullflash_diagnostic.py' -v
bash ./scripts/build-beta895-fullflash-macos.sh
```

The build will refuse any mismatch in the FM-1_783 firmware SHA, generated main source hash, Stage G diagnostic include, protected boot, application slot or linker ceilings. **A STOP is a safety result, not a reason to relax the gates.** The parent project source and stock flash reference remain unchanged by this patch. Only the generated build copy is modified, and any candidate output is deleted if a guard fails.

Expected review artifacts *if* successful:

```
hardware/ac791n/build/Beta895_FullFlash_ReadOnly_Build_Report.txt
hardware/ac791n/build/Beta895_FullFlash_ReadOnly_Preflight.txt
hardware/ac791n/build/Beta895_FullFlash_ReadOnly_Review_Bundle.zip
hardware/ac791n/build/FM1_BBoy_Beta895_FM-1_784_DIAGNOSTIC_REVIEW_ONLY.fwsc
```

**Send back the build report, preflight and bundled review ZIP; DO NOT install that firmware yet.** The independent ELF/free RAM and protected-flash audits are still required. Stage M's extra service may exceed the narrow app-size headroom. If so, stop and consider an isolated minimal diagnostic profile rather than weakening the 16-KiB reserve.

## Read-only host client (do not run until firmware separately audited and installed)

After an approved Stage M diagnostic is physically installed and the FM-1 is on the application USB RECOVERY screen, use a working `mido`/`python-rtmidi` interpreter on the **Mac**, not the Ubuntu VM. First list ports without touching the device:

```
python3 scripts/fm1-stageM-double-read.py --list
```

Only when separately instructed after review, the client requires **explicit** `--execute-readonly`, `--confirmed-firmware FM-1_784`, `--confirm-app-recovery`, and exact input and output port names. There are **no write/erase requests** in this client. It saves matching reads as `flash-read-1.bin` and `flash-read-2.bin` under `~/Documents/FM1 B-Boy/Full Flash Backup`. Do NOT send the raw dumps to ChatGPT, GitHub, or anyone else. Only Stage L's short summary report should be uploaded.

When Stage L verifies the matched backup, restore FM-1_783 via the separately known-good M-UPGRADE process, perform the normal musical/FX project recovery from Companion, and resume the storage-ownership investigation. A successful backup does NOT grant write permission to any flash region.

## Still unverified

- Full physical 1 MiB read while active on AC791N in app recovery mode (hardware timing, USB throughput, watchdog).
- Linker/app tail after re-enabling the formerly retired Stage G code; Mac toolchain must decide.
- Stock update loader's physical erase ranges, VM/settings namespace ownership, power-cut and recovery semantics.
- Any automatic ROM-mode boot handoff. This build does **not** implement one.

Keep an original FM-1_783 `.fwsc`, Companion v0.14.30 and the Mac-saved `.bboyproj` backups before any future diagnostic installation.
