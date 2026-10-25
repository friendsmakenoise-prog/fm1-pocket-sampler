# B-Boy USB phase 2 — repeat-identity diagnostic and capabilities roadmap

## Completed/available on the *existing* firmware

- The user has physically confirmed the SysEx identity request/reply (`FM-1_...`) with the actual FM-1 (Companion v0.6/0.7).
- Companion v0.8 can run **three** existing identity-only commands sequentially, reporting successful replies and per-round-trip time. This is a stability smoke test **only**, not USB bulk-transfer bandwidth, MIDI/audition coexistence, physical flash-capacity detection, or disconnection under load.
- Only OTA 0x11 identity is transmitted; no `M-UPGRADE`, UBOOT, erase, write, staging or sample transfer command is present in v0.8.

## Proposed read-only Beta 6.9.4 handshake (NOT YET BUILT)

Introduce a separate B-Boy SysEx namespace distinct from OTA's 0x00,0x59 envelope. Proposed development-only message (raw 7-bit payload within F0..F7):

```
F0 7D 42 42 01 01 F7    # GET_CAPS request, no destructive operation
F0 7D 42 42 01 41 ... F7 # bounded capability reply, to be specified + CRC
```

The reply should report **observed** capabilities, not free-space guesses: identity, sample rate and encoding, three *fixed* embedded ROM bank sizes, app and RAM build budgets, flash JEDEC ID, and an explicit `writable_sample_capacity = UNKNOWN` status while unverified.

The USB handler must inspect incoming frames before the inherited `ota_service()` consumes them, and leave non-B-Boy frames untouched. Preserve M-UPGRADE and the dual-OCT recovery chord, transport/audio ISR timing, and the OTA-only flash-write gate `0xE0000..0xE5000`. No flash read or write is needed for the first GET_CAPS revision.

Before any firmware candidate is flashed, build on the user's Mac, then upload the `.fwsc`, its build report and preflight for **independent binary audit**. The current reference is Beta6.9.3 / `FM-1_990`; preserve the existing verified rollback.

## Flash-map caution

The stock V15 firmware layout declares an application area ending at the VM reservation; VM begins physically near 0x97000 and spans 0x56000; USR starts near 0xEA000. The reference Felucca storage project also sketches data sectors in 0x97000..0xE0000, but this is **not evidence that those sectors are empty or safe for B-Boy**. Never expand the flash writer without verifying stock VM/USR/recovery interactions on the actual FM-1.

## USB sample transfer (AFTER storage validation)

- Keep the active three ROM sources as fallback until transferred data is committed and checksummed.
- Define chunked, sequenced SysEx with CRC, acknowledgement, timeout/retry, per-slot allocation and a separate final commit.
- Strictly bound in-RAM buffers (the USB driver currently holds one ~640-byte collected frame) and never program flash from USB ISR.
- For the **variable-length** future bank, use explicit offsets/lengths for A/B/C. Preserve drum-bank and project-save metadata as separate allocations.
- New-format `.bbpool` assets in Companion v0.8 are only offline fixtures for validating the future packer/decoder and budgeting. **Current firmware cannot import them**.

## Tests users can do now

1. Connect the FM-1 over USB-C and open Companion v0.8 > USB Connection.
2. Verify read-only identity once.
3. Run '3× USB link stability check (read-only)'. It should return 3/3 same identities if stable. A disconnect, timeout, or changed identity is reported.
4. Do NOT start a firmware update or expect real storage capacity/transfer to appear.
