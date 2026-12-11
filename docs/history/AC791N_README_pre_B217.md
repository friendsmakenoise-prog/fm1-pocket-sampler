# FM-1 B-Boy AC791N hardware target

The desktop/core project remains the feature-complete prototype. This directory contains the deliberately staged native AC791N/WL82 hardware bring-up.

## Current target: Hardware Beta 2.2 — Four-Voice Polyphony Proof

Beta 2.1 (`FM-1_821`) is now hardware-proven. The six-op voice is clean, the note-off click is gone with the LCD/audio guard, rapid key stress produces no stuck notes, recovery remains intact and one active voice peaks around 366 us against an approximately 5805 us half-buffer deadline.

Beta 2.2 (`FM-1_822`) keeps that exact fixed-patch FM/audio/recovery path and expands only the temporary voice allocator/render loop to **four simultaneous six-operator voices**. Allocation uses a free voice first, then a releasing voice, then deterministically steals the oldest active voice.

Because the display is still foreground/polled, live LCD traffic remains blocked while any voice envelope is active. Instead, after the release tails finish the screen reports:

- `LAST` — last triggered MIDI note;
- `VPEK` — peak active voice count for the completed phrase;
- `FMUS` — peak render time for that phrase, reset when a clean new phrase starts.

This gives a direct 1/2/3/4-voice hardware scaling curve without reintroducing the display-induced click.

Build with:

```bash
./scripts/build-hardware-beta22-macos.sh
```

The generated review set is `FM1_BBoy_Hardware_Beta22.fwsc`, `Beta22_Build_Report.txt`, and `Beta22_Preflight.txt`.

## Previous target: Hardware Beta 2 — First Native 6-Op FM Voice

Hardware Beta 0.1 recovery and Hardware Beta 1 native audio have both now been validated on the real FM-1. The proven recovery and codec path are retained unchanged as the baseline for Beta 2.

Beta 2 crosses one new boundary only: **replace the triangle hardware tone with a real six-operator FM synth voice and measure its actual render cost on the AC791N**.

### What Beta 2 does

- boots at the stock FM-1 application entry point `0x02000120`
- keeps the proven watchdog, LCD, control matrix, USB identity and M-UPGRADE recovery path
- identifies to M-UPGRADE as `FM-1_820`
- keeps the proven ALNK0/I2S + external-codec output path from Beta 1
- renders one native six-operator sine-FM voice
- uses two independent three-operator stacks, summed as two carriers, so all six operators are active
- uses fixed operator ratios plus four-stage per-operator amplitude envelopes
- plays monophonically with last-note priority across all 27 physical keys, F3..G5
- reads the physical MASTER pot and scales the FM output in software
- exposes `FMUS`, the peak microseconds spent rendering one 256-frame audio half
- stops the FM/audio path before USB recovery / OTA handoff
- keeps OCT- at power-on as application USB recovery
- keeps OCT- + OCT+ held for 3 seconds as running application USB recovery
- explicitly ignores the separate mask-ROM UBOOT soft key
- still performs no normal project/sample/preset writes

Beta 2 remains intentionally **monophonic and fixed-patch**. It is a CPU/timing and musical-audio proof, not yet the exact DX7 engine. The following are deferred: msfa/Dexed parameter scaling, 32 DX7 algorithms, operator feedback, pitch EG, LFO, VCED/VMEM patch loading, Yamaha SysEx and polyphony.

## Hardware acceptance so far

### Beta 0.1 — recovery/control shell

Proven on the real unit:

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

All 27 physical keys, all front-panel buttons, all seven rotary encoders, simultaneous key/button input, battery-only boot and USB hot-plug were also validated.

### Beta 1 — native audio

Proven on the real unit:

- `FM-1_810` boots and reports `AUDIO READY`
- B-Boy-generated native audio reaches the FM-1 output
- the 27-key pitch table behaves correctly across the keybed
- MASTER gives smooth software level control
- repeated note-on/note-off/retrigger works cleanly
- audio stops cleanly before running recovery
- M-UPGRADE remains available in recovery
- normal boot after recovery retains working audio
- OCT- boot recovery remains functional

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

The physical keyboard is **27 keys**, F3..G5. The separate 24-key value in the desktop sampler design is the maximum chop mapping, not the hardware key count.

## Beta 2 recovery architecture

```text
power on
  |
  +-- OCT- held --> application USB recovery
  |                  |-- USB MIDI
  |                  |-- M-UPGRADE handshake
  |                  `-- official OTA loader staging
  |
  `-- normal --> Beta 2 FM diagnostics
                  |-- 27-key keybed -> monophonic six-op FM voice
                  |-- MASTER -> software output level
                  |-- FMUS -> peak half-buffer render time
                  |-- USB/M-UPGRADE remains alive
                  `-- OCT-/OCT+ 3 s --> application USB recovery
```

Only if application-level recovery itself becomes unreachable would the separate RP2040/mask-ROM Transporter path be required.

## Flash/package invariants

The official user-supplied V15 `FM-1.fwsc` remains the package template. Beta 2:

- keeps the official V15 outer package structure
- keeps official `ota.bin` byte-for-byte
- keeps stock UBOOT/config bytes byte-for-byte
- keeps stock app-slot/VM/BTIF/USR/key_mac package geometry and contents
- retains the stock 344 KiB VM reservation
- replaces only the contents of the existing stock `app.bin` slot and the CRCs that necessarily describe that changed payload

The application direct flash writer still accepts **only** OTA staging `0xE0000..0xE5000`. There is no normal project/sample/preset flash API in Beta 2.

## Build dependency / licence boundary

Low-level FM-1 hardware, USB and OTA code is compiled at build time from the GPL-3.0-only SLOOP project:

`isod89/sloop-fm1` commit `d691ba7b2d922f1a1f41a3622cffe29ce41c5506`

The audio register sequence is also derived from that pinned GPL HAL. The compact Beta 2 six-op FM test voice is B-Boy project code, but the resulting AC791N firmware remains GPL-3.0-only because of the linked SLOOP hardware/recovery code. The desktop/core source boundary remains separate.

## Build on macOS

The existing Beta 0.1/Beta 1 setup is reused. If the pinned dependency and JieLi toolchain are already present, there is no new setup step.

```bash
cd /Users/frien/Documents/GitHub/fm1-pocket-sampler
./scripts/build-hardware-beta2-macos.sh
```

The official M-VAVE V15 file must still exist locally at:

```text
hardware/ac791n/reference/FM-1.fwsc
```

Expected review artefacts:

```text
hardware/ac791n/build/bboy_beta2.bin
hardware/ac791n/build/FM1_BBoy_Hardware_Beta2.fwsc
hardware/ac791n/build/Beta2_Build_Report.txt
hardware/ac791n/build/Beta2_Preflight.txt
```

**Do not flash immediately.** Upload the `.fwsc` and both reports for byte-level review first, exactly as with the previous hardware betas.

## Beta 2 build gates

The builder rejects the firmware if any of these fail:

- app exceeds the exact stock V15 slot
- entry stub / entry address differs
- RAM `.data + .bss` exceeds 96 KiB
- RAM-resident flash driver exceeds its 24 KiB execution region
- RAM-resident flash code contains a `call` instruction back into XIP
- USB/OTA/flash recovery anchors are removed by optimisation/link-time GC
- native audio anchors are removed by optimisation/link-time GC
- six-op note-on, note-off or render anchors are removed by optimisation/link-time GC
- the linked app loses its recovery/FM identity markers
- the linked app contains the `usb_update_mode` mask-ROM mailbox string
- golden V15 package preflight fails

The existing Beta 0.1 stock round-trip test remains the canonical package repacker check.
