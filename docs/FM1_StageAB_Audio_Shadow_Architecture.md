# Stage AB — Sample A transfer and durable shadow prototype

## What is proven already

Physical **FM-1_790** saves musical projects, survives power cycles and sends projects to Companion. Crate **v0.14.35** also completes a *read-only* capability handshake over the user's USB MIDI ports, reporting 3 × 76,800 encoded bytes, u-law mono at 14,400 Hz and **0** authorised writable sample bytes.

These are separate from B-Boy project journal sectors **0xA0000–0xA3FFF**.

## Proposed Sample A *prototype* storage, not allocated/authorised

| Component | Physical NOR offsets | Bytes | State |
|---|---|---:|---|
| Sample A copy 0 | `0xA4000..0xB6FFF` | 77,824 | OEM VM; unallocated proposal |
| Sample A copy 1 | `0xB7000..0xC9FFF` | 77,824 | OEM VM; unallocated proposal |
| B-Boy project journal | `0xA0000..0xA3FFF` | 16,384 | Existing experimental physical SAVE |
| Factory audio A/B/C | embedded app ROM | 230,400 | Immutable fallback; retained |

Each 19-sector audio slot holds a 256-byte first-page commit area, then 76,800 data bytes. No gaps cross erase-sector or 256-byte NOR page boundaries. The active slot is the latest verified generation with valid header CRC and entire-data CRC32. A new upload erases and streams exclusively into the **inactive** slot, verifies complete readback, and programs the header **last**. An interruption before that commit cannot replace the current valid copy. The fallback is the existing ROM A when neither shadow copy validates.

This layout is useful for the **single A prototype** only. It is *not* a proven final A/B/C allocator: six independent 19-sector copies would require 456 KiB, exceeding the manufacturer's 352 KiB VM partition even before project journal and VM metadata. The final design needs a shared staging pool, flexible durations or a different verified audio allocation.

## Device integration work that has NOT been done

1. Verify the OEM VM's actual reserved/free-sector ownership. Blank historical bytes do not authorise this region. The current FM-1 has already written project data since the backups were captured.
2. Fit an actual BBX1 SysEx receiver with per-chunk acknowledgements, retransmission and timeout limits. This Stage AB Python receiver is an **offline simulator**.
3. Implement audio-ISR-safe playback from the active external sample (NOR XIP/plaintext access, cache coherence and interrupt/race safety) with existing ROM A fallback. This source **does not** change `bb420_sample_at()`.
4. Ensure effects, sequencer, sample chops, project identity and Companion update when a user-selected audio asset changes.
5. Recover sufficient application code space: FM-1_790 has only ~1,100 bytes above the agreed 16 KiB reserve. The current core is not assumed to fit unmodified.
6. Independently check firmware/ELF/flash writes and conduct a recovery-backed physical trial. Transfer must stop playback before erasing/programming, and device firmware upgrades must not silently erase user audio.

## Test and safety boundary

`bbx_sample_a_shadow.c` requires `-DBBX_STAGEAB_HOST_TEST=1`, otherwise compilation is a hard error. It contains no USB controller, on-device HAL, driver bind or flash writer. The test's simulated NOR model enforces only **1→0** page programming, 4 KB erase alignment, pages ≤256 bytes and `0xA4000..0xCA000` bounds. Host tests include 66 failures at varying write stages, CRC corruption, repeated/out-of-order data, host/Companion 2,400 packet reconstruction and exact-source app clone.

Current Crate Device Link is unchanged; **FM-1_790 remains hot-swap LOCKED**. The new Companion panel explicitly says **NO USB SEND**. No feature in Stage AB can program the FM-1.
