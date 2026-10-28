# Stage AH: partition migration proposal, not storage authorisation

The FM-1_791/792 current audio source samples occupy physical ranges
`0x4C4B7..0x848B7`, overlap 4 KiB erase-sector boundaries, and are covered
by `app.bin` and `app_area_head` JLFS CRCs. **Never erase in place.**

A hypothetical *one-time firmware migration* could omit the 230,400B sample
arrays from the executable and place single copies into 3 independent
19-sector slots from `0x56000..0x8F000`. This fits geometrically below OEM VM
`0x93000` while keeping the 16 KiB region `0x8F000..0x93000` unallocated.

**Crucial qualifier:** The estimated app end at `0x55800` comes from arithmetic
`0x4120 + 563936 - 230400`, *not from compiling the asset-free source*.
Real linker layout, address references, runtime audio playback, bootloader and
vendor directory CRC compatibility are not proven. The existing `app.bin` file
and `app_area_head` CRCs cover the proposed pool; just aligning writes is
insufficient. A legitimate rewrite needs new partition/metadata ownership and
independent boot/update checks. Currently authorised audio-write capacity is
**zero bytes**.

The Stage AH candidate preserves all original samples in ROM, but introduces a
single access point used by chop playback, preview and waveform rendering:
`bb420_sample_at()` -> `bbah_phrase_code()` -> read-only slot registry. Nothing
updates these pointers on device. This moves the source structure toward
runtime-validated slot descriptors without allocating or programming sectors.

Phrase audio future workflow: Companion vault project+audio backup -> blank
project gate -> byte-stream upload + verify -> replace one slot. Drum swap
remains direct (the pattern's MIDI notes do not change). No duplicate permanent
on-device audio copies are required.
