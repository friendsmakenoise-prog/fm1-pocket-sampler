# USB phase 1 — currently deployed firmware, read-only communication test

## Why we can test it now

The pinned SLOOP firmware USB MIDI layer collects SysEx frames (`firmware/src/usb.c`).
The existing OTA **normal-operation service** supports an identity command 0x11;
`ota_service()` answers with a 27-byte product ID. This happens outside an
OTA firmware transfer session and does **not** call `ota_erase` or `ota_prog`.
The Beta693 generation chain inherits `usb.c` + `ota.c` from this pinned HAL.

Payload fields (before 8-to-7 bit packing):

```
00 59 11 00 00 00 FF
│  │  │  └─ zero-length body, inverted checksum of zero = FF
│  │  └─ identity command ONLY
└───┴──── header prefix consumed by OTA normal service
```

USB SysEx request: `F0` + 7-bit LSB-first packing of above + `F7`.
The reply is `F0 + pack7(00 59 11 1B 00 00 <27-byte ID> checksum) + F7`.
The parser validates header, command, payload length, checksum and FM-1 ID.

## Negative space — not implemented

- No sample or drum audio transfer.
- No firmware installer or OTA staging flash writes.
- No disk erase, NV-sector writes or project restore.
- No mask-ROM UBOOT command, M-UPGRADE start message or recovery shortcut.
- No operations against stock VM/USR/BTIF/OTA/key_mac.
- No automatic sending; the user explicitly clicks the identity-only button.

## Physical test

1. Plug the actual FM-1 into USB and turn it on.
2. Install `mido python-rtmidi` in Python 3.13 using the README command.
3. Launch Companion v0.8 > USB Connection > Refresh MIDI ports.
4. Choose the matching FM-1 USB MIDI input/output. If there is exactly one
   Felucca/FM-1 pair, the interface suggests it without transmitting.
5. Click **Test FM-1 identity (read-only)**. Observe the product identity.
6. If timeout, report port names and whether normal MIDI was available. Do
   NOT start reflash just to get a handshake in phase 1.

## Physical test status

The user confirmed on 2026-10-13 that the Companion v0.6 identity test
successfully read the FM-1 firmware version from the connected unit.
That verifies the live SysEx identity exchange, NOT audio transfer, flash
read/write permissions or project saving. The v0.7 USB module is unchanged.

## Next firmware milestone (after identity handshake)

1. Validate physical USB throughput, connect/disconnect behavior, MIDI audio
   coexistence and multiple identity requests without the OTA recoverer stalling.
2. Hardware-safe read-only storage-map verification (no assumption about VM
   0x93000..0xE8FFF or user sample partitions).
3. Implement a new separate application command namespace for `GET_INFO`,
   `PROJECT_DUMP`, `SAMPLE_TRANSFER` ONLY after bounded buffer/state review.
4. Never allow writes outside verified regions. Use A/B journal, CRC commit-last
   and power-loss tests before physical storage writes.

The host-only phase does not replace the independent FWSC audit process.
