# FM-1 B-Boy Stage Z — Sound hot-swap foundation

**No firmware changes in this release. No sample/NOR writes to FM-1_790.**

## Current installed reality

- FM-1_790 is physically verified to persist projects; Companion 0.14.33 loads/saves those projects.
- A/B/C audio is still compiled into FM-1_790 (`3 * 76,800 = 230,400` 8-bit G.711 u-law mono bytes at 14,400 samples/sec). Each slot lasts 5.333 seconds.
- Present USB project sync uses manufacturer-independent SysEx `7D 42 42 01`. This is **not** an audio-bank writer.
- Active FM-1_790 app has 1,100 B above the protected 16 KiB reserve. NOR sample allocation and physical ownership remain unresolved. Project journal occupies the experimental 0xA0000..0xA3FFF VM allocation; do not overlap it.

## New BBX1 *proposal*: keep project sync separate

- New non-commercial SysEx namespace: `F0 7D 42 42 02 ... F7`.
- Header: `7D 42 42 02`, operation, 14-bit nonce, slot (A=0/B=1/C=2), 14-bit sequence, payload byte count (0..32); encoded payload as high/low 4-bit nibbles; BEGIN carries 27 bytes (length + CRC32 + first 16 bytes of SHA256 + 14,400-Hz rate + encoding ID); trailing modulo-128 complement checksum.
- Operations: CAPS `0x10`, BEGIN `0x11`, DATA `0x12`, VERIFY `0x13`, ACTIVATE `0x14`, ABORT `0x15`.
- The host will NEVER send BEGIN without an audited device capability reply. The staged sample is SHA-256 and CRC32 checked locally first. Future firmware must verify entire received payload **before** atomic activation. Stop transport and release notes before programming NOR. A/B/C and project referential identity must be coordinated.
- Current **FM-1_790 has no BBX1 parser or writer**. v0.14.34 builds and validates packets only in host tests; no outbound interface is implemented.
- Future activation must also verify immutable safety boundaries and ensure existing journal and boot/updater sectors cannot be erased. Retention after OTA must be tested separately.

## Companion v0.14.34 — THE CRATE

- A retro/hip-hop inspired warm charcoal, cream, dusty orange and turquoise navigation hub, for **practical** access to all the current editors.
- A/B/C per-slot selection takes you directly into the existing waveform editor, with real audition, trims, normalise, time-fit and offline sample preparation.
- 'CHECK A/B/C FILES + EXPORT STAGING MANIFEST' verifies prepared `.ulaw` payloads and metadata, creates `BBOY_Crate_Staged_Samples.bbcrate.json` with checksums. Allows partial A/B/C staging.
- All former tabs, FM-1_790 project sync and storage planner remain available. No false 'Send' button or storage-free meter.
- Long-recording three-way A/B/C split, variable pool and drag/drop drum kit transfer **not added** in this stage. They follow the verified transport.

## Proposed next firmware milestone

1. Verify a **separate owned flash allocation** for removable audio (not simply blank manufacturer VM sectors), compatible with firmware updates and the project journal.
2. Build a **read-only capability** firmware endpoint and confirm it against host protocol negotiation; do not grant write until an independent audit.
3. Add bounded staging/verification/activation for one disposable A sample on the device, preserving project state. Compare readback checksum and audio playback after reboot.
4. Extend to independent B/C, then drum pads, FM `.syx` voice tables and editable bass presets, all under one asset catalog. The longer recording A/B/C split follows as a UI/manifest feature.

**GPL note:** This stage adds no new firmware/HAL. Future linked target code must preserve existing SLOOP GPL-3.0 source provenance.
