# FM-1 B-Boy AC791N hardware target

The desktop/core project remains the feature-complete prototype. This directory
contains the deliberately staged native AC791N/WL82 hardware bring-up.

## Current target: Hardware Beta 1 — Native Audio Bring-Up

Hardware Beta 0.1 has now been validated on the real FM-1. The tested unit
successfully completed stock V15 -> B-Boy -> stock V15 rollback, normal and
boot-time application recovery, all 27 physical keys, all panel buttons, all
seven rotary encoders, simultaneous key/button input, battery-only boot and USB
hot-plug. The recovery shell is therefore retained as the baseline for Beta 1.

Beta 1 adds one new hardware boundary only: **native audio output**.

### What Beta 1 does

- boots at the stock FM-1 application entry point `0x02000120`
- keeps the Beta 0.1 watchdog, LCD, physical-control and M-UPGRADE recovery path
- identifies to M-UPGRADE as `FM-1_810`
- brings up the FM-1 ALNK0/I2S output and external codec using the pinned SLOOP
  hardware sequence
- runs a deliberately small 256-frame double-buffered stereo output path
- maps the real 27-key keybed, F3..G5, to a low-level triangle test tone
- if several keys are held, the lowest held key is used in this bring-up build
- reads the physical MASTER pot and scales the test tone in software
- starts silent until the first valid MASTER reading
- stops audio before USB recovery / OTA handoff
- keeps OCT- at power-on as application USB recovery
- keeps OCT- + OCT+ held for 3 seconds as running application USB recovery
- explicitly ignores the separate mask-ROM UBOOT soft key
- still performs no project/sample/preset writes

This build intentionally **polls** the audio DMA half-buffer flag rather than
adding the full production interrupt/timer audio scheduler. That is a bring-up
choice: first prove codec/output/key-to-sound behaviour while changing as little
as possible around the already-proven recovery path.

### Beta 0.1 acceptance result

The following is now proven on hardware rather than inferred from static review:

```text
Official V15
  -> flash B-Boy Beta 0.1
  -> custom code boots
  -> LCD / controls / USB identity work
  -> OCT- + OCT+ enters application recovery
  -> OCT- held at power-on enters application recovery
  -> recovery accepts official V15
  -> official V15 restores and boots normally
```

The tested control map is:

```text
ENCODERS
0 SELECT
1 ALGORITHM
2 K1
3 K2
4 K3
5 K4
6 PRESETS

BUTTON BITS
0001 OCT-
0002 OCT+
0004 FX
0008 SEL
0010 ENV
0020 LFO
0040 EDIT
0080 GLO
0100 HOME
0200 SAVE
0400 ARP
0800 SEQ
1000 PLAY/STOP
2000 REC
```

The physical keyboard is **27 keys**, F3..G5. The separate 24-key number used in
the desktop sampler design is the maximum chop mapping, not the hardware key
count.

## Recovery architecture

```text
power on
  |
  +-- OCT- held --> application USB recovery
  |                  |-- USB MIDI
  |                  |-- M-UPGRADE handshake
  |                  `-- official OTA loader staging
  |
  `-- normal --> Beta 1 audio diagnostics
                  |-- keybed -> low-level test tone
                  |-- MASTER -> software output level
                  |-- USB/M-UPGRADE remains alive
                  `-- OCT-/OCT+ 3 s --> application USB recovery
```

Only if application-level recovery itself becomes unreachable would the
separate RP2040/mask-ROM Transporter path be required.

## Flash/package invariants

The official user-supplied V15 `FM-1.fwsc` remains the package template. Beta 1:

- keeps the official V15 outer package structure
- keeps official `ota.bin` byte-for-byte
- keeps stock UBOOT/config bytes byte-for-byte
- keeps stock app-slot/VM/BTIF/USR/key_mac package geometry and contents
- retains the stock 344 KiB VM reservation
- replaces only the contents of the existing stock `app.bin` slot and the CRCs
  that necessarily describe that changed payload

The application direct flash writer still accepts **only** OTA staging
`0xE0000..0xE5000`. There is no normal project/sample/preset flash API in Beta 1.

## Build dependency / licence boundary

Low-level FM-1 hardware, USB and OTA code is compiled at build time from the
GPL-3.0-only SLOOP project:

`isod89/sloop-fm1` commit
`d691ba7b2d922f1a1f41a3622cffe29ce41c5506`

The Beta 1 audio register sequence is also derived from that pinned GPL HAL.
Those upstream sources are not vendored into this project. The resulting AC791N
Beta 1 firmware is therefore GPL-3.0-only; the desktop/core source boundary
remains separate.

## Build on macOS

The Beta 0.1 setup is reused. If the pinned dependency and JieLi toolchain are
already present, there is no new setup step.

```bash
cd /Users/frien/Documents/GitHub/fm1-pocket-sampler
./scripts/build-hardware-beta1-macos.sh
```

The official M-VAVE V15 file must still exist locally at:

```text
hardware/ac791n/reference/FM-1.fwsc
```

Expected review artefacts:

```text
hardware/ac791n/build/bboy_beta1.bin
hardware/ac791n/build/FM1_BBoy_Hardware_Beta1.fwsc
hardware/ac791n/build/Beta1_Build_Report.txt
hardware/ac791n/build/Beta1_Preflight.txt
```

**Do not flash immediately.** Upload the `.fwsc` and both reports for byte-level
review first, exactly as with Beta 0.1.

## Beta 1 build gates

The builder rejects the firmware if any of these fail:

- app exceeds the exact stock V15 slot
- entry stub / entry address differs
- RAM `.data + .bss` exceeds 96 KiB
- RAM-resident flash driver exceeds its 24 KiB execution region
- RAM-resident flash code contains a `call` instruction back into XIP
- USB/OTA/flash recovery anchors are removed by optimisation/link-time GC
- Beta 1 native-audio anchors are removed by optimisation/link-time GC
- the linked app loses its recovery/audio identity markers
- the linked app contains the `usb_update_mode` mask-ROM mailbox string
- golden V15 package preflight fails

The existing Beta 0.1 stock round-trip test remains the canonical package
repacker check.
