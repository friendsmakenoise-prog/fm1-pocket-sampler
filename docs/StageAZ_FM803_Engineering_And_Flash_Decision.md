# Stage AZ / FM-1_803 — Working-geometry hardware candidate

## Rationale

The previous FM-1_795 failed to boot after the application-area length and
`cfg_tool.bin` address were moved. Merely changing startup timing (FM-1_800,
801) or disabling samples (FM-1_802) cannot prove compatibility. This
candidate instead uses the **known-working FM-1_793 firmware layout** and
provides new USB-MIDI functionality that can actually be tested on hardware.

## Hardware-visible scope

1. Keep normal A/B/C phrase playback (and drum/synth/seq/FX) **unchanged**.
2. Real USB BBX1 receiver now accepts slots **0/1/2** in rehearsal mode,
   verifies exactly 76,800 bytes at 14,400Hz u-law, with session-slot binding,
   CRC and transport-idle checks. Nothing in this path writes NOR or alters
   the active phrases.
3. HOME SAVE via the obsolete B-Boy project journal at `0xA0000..0xA3FFF`
   is **read-only / locked**. Current music remains in RAM; persistent backup
   should be in Companion. Do not confuse a receipt VERIFIED response with
   permanent audio replacement.
4. The original manufacturer OTA flash updater and recovery-key handling are
   unchanged at source level.

## Exact package contract

The independently verified FM-1_793 FWSC is the sole parent. No partition,
`app_area_head` length, app.bin length, config address, VM descriptor or
protected UFW payload is changed. The only permitted physical flash-byte
differences are application bytes and the top/application checksum fields.
The identity is changed to `FM-1_803` by the normal UFW identity wrapper.

**Important:** Stage D previously carried three audio streams into the linked
FM-1_793 application after compilation. The generated C source contains
different full-length arrays. The Stage AZ packager detects each of the three
compiled arrays and replaces it with the **actual played** FM-1_793 stream.
All three original hashes and exactly-one-copy presence are mandatory. No
blind binary position edits are allowed; each linker block is located by full
76,800-byte content and stopped on ambiguity.

## Test and promotion policy

- Native C CRC/USB protocol, source auth and sample-carry fixture tests run
  on the host before the Mac hardware linker.
- The real JieLi linker must keep the original **16,384B application tail**.
- A firmware SHA-256, complete decrypted JLFS comparison and backup/recovery
  preflight report must be reviewed before a controlled device flash.
- If the candidate passes independent audit and the owner elects to install:
  disconnect other MIDI software, back up the current project, confirm the
  FM-1_793 recovery image and full-flash copies, use M-UPGRADE, then test:
  boot, display, keys, drum sounds, A/B/C audible patterns, transport, USB
  identity `FM-1_803`, BBX1 A/B/C CRC rehearsal and intentional ACTIVATE lock.
- Restore the known-good FM-1_793 firmware via the previously successful
  M-UPGRADE recovery procedure if anything fails. Do not run any hardware
  write experiments at the new sample partition offsets.

## Important limitation

This is an actual *hardware-operational* update, but NOT yet persistent sample
hot-swapping. That requires a boot-proven storage migration and full Companion
backups. The goal is to resume measured hardware feature integration without
putting an unverified JLFS partition layout onto the FM-1.
