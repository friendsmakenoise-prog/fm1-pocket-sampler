# v0.9.1 — Hardware Beta 0.1 / USB Recovery First

Hardware-only safety iteration. Desktop/core musical behaviour remains frozen
at v0.8.0.

## Changes

- Retires the unflashed Beta 0 candidate after review showed its OCT rescue
  entered mask-ROM UBOOT and therefore still required the RP2040 Transporter.
- Adds a minimal application-level USB MIDI + M-UPGRADE recovery service.
- Boot with OCT- held enters recovery without starting the normal diagnostic
  path.
- Holding OCT- + OCT+ for 3 seconds switches a running Beta 0.1 into recovery.
- Normal mode keeps the same updater service alive continuously.
- Uses package identity `FM-1_801`.
- Retains the official V15 `ota.bin`, UBOOT, config and stock flash geometry.
- Restricts direct application flash erase/program operations to OTA staging
  `0xE0000..0xE5000` only.
- Explicitly ignores the mask-ROM UBOOT SysEx soft key.
- Adds a binary build gate that rejects the app if the `usb_update_mode` key is
  linked into the image.
- Adds `.ram_text` verification: flash-off code must contain no calls into XIP.
- Fixes the setup script so the upstream toolchain installer is invoked via
  `bash` and does not depend on its executable bit.

## Still intentionally absent

FM synthesis, sampler playback/recording, sequencer, effects, UAC audio,
project storage and preset writes remain disabled in the first hardware boot.
