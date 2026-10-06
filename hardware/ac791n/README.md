# FM-1 B-Boy AC791N hardware target

The desktop/core project remains the feature-complete prototype. This directory
contains the deliberately staged native AC791N/WL82 hardware bring-up.

## Current target: Hardware Beta 0.1 — USB Recovery First

Beta 0.1 replaces the retired Beta 0 first-flash candidate. **Beta 0 must not be
flashed**: its physical rescue route entered mask-ROM UBOOT, which needs the
external RP2040 Transporter. Beta 0.1 fixes that before any hardware flash.

### What Beta 0.1 does

- boots at the stock FM-1 application entry point `0x02000120`
- initializes the watchdog, 240x240 LCD and physical control matrix
- displays `FM-1 B-BOY / HARDWARE BETA 0.1`
- shows live key/button/encoder activity
- exposes USB MIDI continuously
- answers the M-UPGRADE-compatible identity handshake as `FM-1_801`
- supports the normal two-stage M-UPGRADE path using the **official V15
  `ota.bin` retained in the package**
- **hold OCT- during power-on** to enter a minimal application-level USB
  recovery loop directly
- **hold OCT- + OCT+ for 3 seconds** while running to switch into that same
  application-level USB recovery loop
- explicitly ignores the separate mask-ROM UBOOT soft key
- contains no synth, sampler, sequencer, project storage or preset writes yet

### Recovery architecture

```text
power on
  |
  +-- OCT- held --> application USB recovery
  |                  |-- USB MIDI
  |                  |-- M-UPGRADE handshake
  |                  `-- official OTA loader staging
  |
  `-- normal --> Beta 0.1 diagnostics
                  |
                  +-- USB/M-UPGRADE remains alive
                  `-- OCT-/OCT+ 3 s --> application USB recovery
```

Only if application-level recovery itself becomes unreachable would the
separate RP2040/mask-ROM Transporter path be required.

## Flash/package invariants

The official user-supplied V15 `FM-1.fwsc` is the package template. Beta 0.1:

- keeps the official V15 outer package structure
- keeps official `ota.bin` byte-for-byte
- keeps stock UBOOT/config bytes byte-for-byte
- keeps stock app-slot/VM/BTIF/USR/key_mac package geometry and contents
- retains the stock 344 KiB VM reservation
- replaces only the contents of the existing stock `app.bin` slot and the CRCs
  that necessarily describe that changed payload

The application is additionally compiled so its own direct flash writer accepts
**only** the OTA staging window `0xE0000..0xE5000`. It has no API for normal
project/sample/preset writes in this beta.

## Build dependency / licence boundary

Low-level FM-1 hardware, USB and OTA code is compiled at build time from the
GPL-3.0-only SLOOP project:

`isod89/sloop-fm1` commit
`d691ba7b2d922f1a1f41a3622cffe29ce41c5506`

Those sources are not vendored into this project. The setup script retrieves the
exact pinned source. The resulting AC791N Beta 0.1 firmware is therefore treated
as GPL-3.0-only; the desktop/core source boundary remains separate.

## Build on macOS

Prerequisites: Docker Desktop, git and Python 3. If Beta 0 setup has already been
completed, the toolchain/dependency should already be present.

```bash
cd /Users/frien/Documents/GitHub/fm1-pocket-sampler
./scripts/setup-hardware-beta01-macos.sh
```

The official M-VAVE V15 file should be at:

```text
hardware/ac791n/reference/FM-1.fwsc
```

Then build:

```bash
./scripts/build-hardware-beta01-macos.sh
```

Expected review artefacts:

```text
hardware/ac791n/build/bboy_beta01.bin
hardware/ac791n/build/FM1_BBoy_Hardware_Beta01.fwsc
hardware/ac791n/build/Beta01_Build_Report.txt
hardware/ac791n/build/Beta01_Preflight.txt
```

**Do not flash immediately.** Upload the `.fwsc` and both reports for byte-level
review first.

## Additional Beta 0.1 build gates

The builder rejects the firmware if any of these fail:

- app exceeds the exact stock V15 slot
- entry stub / entry address differs
- RAM `.data + .bss` exceeds 96 KiB
- RAM-resident flash driver exceeds its 24 KiB execution region
- RAM-resident flash code contains a `call` instruction back into XIP
- USB/OTA/flash recovery symbols are removed by link-time GC
- the linked app contains the `usb_update_mode` mask-ROM mailbox string
- golden V15 package preflight fails

The stock V15 repacker round-trip remains available:

```bash
python3 hardware/ac791n/tools/build_beta01.py \
  --stock hardware/ac791n/reference/FM-1.fwsc \
  --roundtrip-test
```

Against the frozen official V15 reference this must reproduce the original
`.fwsc` byte-for-byte.
