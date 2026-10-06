# v0.9.0 — Hardware Beta 0

This release starts the real-device phase without adding another desktop sound
feature.

## Hardware target

- Adds `hardware/ac791n/` and the first native pi32v2 application target.
- Beta 0 is a diagnostic bring-up app only: watchdog, LCD and polled controls.
- Live screen shows key, button and encoder activity.
- Hold **OCT- during boot** to request stock JieLi UBOOT.
- Hold **OCT- + OCT+ for 3 seconds** while running to request stock JieLi UBOOT.
- No sampler/synth/sequencer/project/preset flash writes in Beta 0.

## First-flash package policy

- Requires the user's exact official M-VAVE V15 `FM-1.fwsc` as build input.
- Package builder has been round-trip tested: feeding it stock V15's own app
  reproduces the official `.fwsc` byte-for-byte.
- Beta 0 stays inside the exact stock `app.bin` slot (`0x8DFBC` bytes).
- Retains the stock 344 KiB VM reservation; no VM space is reclaimed yet.
- UBOOT/config and all flash bytes before `0x4000` stay stock.
- Flash from physical `0x97000` onward stays stock.
- Official V15 `ota.bin` and all other outer update payloads stay byte-for-byte stock.
- Frozen V15 golden preflight must pass before a candidate is retained.

## Toolchain

- macOS target build uses Docker because JieLi's pi32v2 compiler is Linux x86-64.
- Hardware HAL/CRT is obtained from pinned GPL-3.0 SLOOP source at build time,
  commit `d691ba7b2d922f1a1f41a3622cffe29ce41c5506`.
- The resulting Hardware Beta 0 firmware is GPL-3.0-only. The dependency is kept
  outside the desktop/core source tree and is not bundled in the project ZIP.

## Desktop

The v0.8.0 musical feature set and `.fm1p` project format are unchanged.
