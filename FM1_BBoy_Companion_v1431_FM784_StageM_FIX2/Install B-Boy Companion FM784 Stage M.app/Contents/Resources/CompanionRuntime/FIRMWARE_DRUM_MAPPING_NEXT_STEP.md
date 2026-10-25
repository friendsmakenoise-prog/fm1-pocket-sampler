# Next hardware task (SOURCE DESIGN ONLY — NOT FLASHABLE)

The compiled Beta 6.9.3 embeds 16 variable-length mixed-rate u-law drum samples
in ROM (as constants in the app); A/B/C have a separate 14.4 kHz format.
The canonical initial physical-key-to-internal-voice table is:

  key[0..15] = {7,6,4,3,2,5,1,0,8,9,10,11,12,13,14,15}

This is NOT an identity map. Do not assume pad == key or shift the existing
Beta52 event arrays. The drum sequencer stores events per internal drum voice.

Implementing the Mac editor's mapping on hardware safely requires:

1. Bounded 16-byte mapping validated as exactly one permutation of 0..15.
2. Use this mapping at keyboard-trigger routing (not direct modification of
   BB_SAMPLE_DATA and BB_SAMPLE_LENGTH ROM array addresses).
3. Keep existing drum sequencer events/lane identity unchanged when mapping
   physical keys, unless a separate user-controlled Move Sound + Pattern
   operation explicitly transforms patterns.
4. On-device project Save/Load must preserve the mapping; NEW PROJECT should
   restore the canonical default mapping.
5. Preserve OFFLINE-only behaviour until USB round-trip protocol is tested.
6. Native drum sample replacement requires an independently proven writable
   flash allocation and a read/verify/commit process; do not erase stock VM,
   USR, key_mac, OTA, UBOOT or recovery regions speculatively.
7. Preserve the Beta693 app SRAM, XIP/ROM, boot, recovery, DMA and audio timing
   invariants and audit any new .fwsc before proposing a hardware test.

Companion export artifacts:
- BBOY_DRUM_PAD_MAP_V1 mapping-only JSON
- BBOY_DRUM_KIT_PREP_V1 ZIP with `manifest.json`, `drums.ulaw`,
  and `source_pcm/00.wav` ... `source_pcm/15.wav`.
No current firmware parser for either format exists. These are not
compatible with the existing official OTA loader and must never be flashed.
