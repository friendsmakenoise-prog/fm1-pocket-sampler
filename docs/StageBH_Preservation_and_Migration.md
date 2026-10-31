# Stage BH: verified handoff for one-copy migration

## What the source does

`stagebh_onecopy_hal_service.c` integrates Stage BG's BBX2 receiver into the
existing device USB dispatch. This service is distinct from the original BBX1
receipt-only `0x02` service; BBX2 uses `0x03` and is called first. Unrecognised
frames fall through to the original receiver and OTA stack untouched.

A bounded NOR reader uses the AC791N SFC RAM driver and requires JEDEC `flash_ok`.
RAM-resident 4KiB erase/256-byte program primitives have independent checks for
`0xA0000 <= address < 0xD9000`. **Neither primitive is callable by the protocol
in this build.** The externally reachable adapter methods return an error,
`write_enabled=0`, physical confirmation remains 0, and the build contains a
`#error` for enabling physical writes. The routines are for the next audited
provisioner; do not try to override these locks with compile flags.

The original FM-1_804 project journal uses `0x97000..0x9AFFF`. Nothing in this
stage changes its source, callback binding, or button gestures. The original
recovery routine and bootloader configuration also remain unchanged.

## Single-copy storage

- A header `0xA0000..0xA03FF`, audio `0xA0400..0xB2FFF`
- B header `0xB3000..0xB33FF`, audio `0xB3400..0xC5FFF`
- C header `0xC6000..0xC63FF`, audio `0xC6400..0xD8FFF`

Only one active sound per slot; no hidden stock fallback in the proposed
one-copy runtime. A replacing upload erases the current sound. Interrupted
uploads may require reinstallation from Companion. In particular, there is no
power-loss-atomic replacement of a sound without spare space; the project
journal's A/B strategy must not be confused with the sample one-copy policy.

## Bridge/provisioning sequence (not yet implemented or approved)

1. Keep FM-1_804 factory-sound playback and on-device SAVE operational while
   a temporary (intermediate) firmware uses BBX2 to provision A/B/C sample
   sectors. No additional permanent embedded factory copy in final build.
2. A physical on-device gesture must be designed and tested so the Mac cannot
   unilaterally authorize destructive writes. No changing the SAVE gesture.
3. After every upload, read back all 76,800 bytes and verify SHA-256 on the Mac,
   then verify the committed per-slot CRC on the device.
4. Ensure the updater preserves the data region, including the header and all
   audio sectors, across the switch to the one-copy firmware. Any uncertainty
   must block the firmware swap.
5. Confirm the one-copy runtime actually plays sound from flash (plain XIP)
   before enabling arbitrary replacement; then expand Companion into
   Back Up & Replace / Replace Anyway / Cancel for blank/new projects.

**Do not assume that sectors containing samples are preserved by M-UPGRADE.**
Current historical full-flash inventories prove past occupancy only, not
future update retention. A readback after update is a separate requirement.
