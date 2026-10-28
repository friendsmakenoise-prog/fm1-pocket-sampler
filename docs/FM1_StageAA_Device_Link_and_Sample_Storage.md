# Stage AA: verified physical capability link without another flash update

Installed FM-1_790 provides `bb694_caps_service()` from the compiled
`bboy_beta43.c` in the Stage W review bundle. This is a *read-only* USB-MIDI
command, independent of the working project transfer and new BBX1 asset protocol.

Request SysEx body: `7D 42 42 01 01 nonceLo nonceHi`.
Reply body: `7D 42 42 01 41 nonceLo nonceHi flash_ok codec slots writable
flash_size_5_7bit sample_bytes_5_7bit vm_start_5_7bit vm_end_5_7bit
writable_bytes_5_7bit checksum_7bit`.

This Stage AA implementation requires the exact `FM-1_790` identity,
39-byte framed (37-byte body) response, matching nonce, proper checksum,
and the pinned 790 geometry: 1 MiB physical flash, 230400 ROM sample bytes,
3 fixed slots, codec ID 1, zero writable sample bytes, legacy constants
`0x97000..0xED000` (these constants do NOT establish current OEM VM
ownership). Any unexpected claim of writable audio **fails closed**.

Crate reuses the **exact** MIDI ports already selected in Projects / Sync.
Its read-only handshake runs in a daemon worker thread and updates the UI
through Tk's event dispatcher. Neither transfer BEGIN/DATA nor NOR-writing
functions exist in the new module. The legacy `bboy_projectsync.py` and
Companion file format are completely unchanged.

## Storage engineering constraint, ahead of a real hot-swap

At 14,400 u-law bytes per second, the current three ROM samples require
`3 × 76,800 = 230,400` bytes. That is not available as an arbitrary flash
pool just because the OEM VM contains blank bytes. A power-loss-safe
individually replaceable slot needs a verified storage scheme, with a
staging copy or equivalent rollback; allocating the full 3-slot bank twice
would require 460,800 bytes before overhead. The existing B-Boy SAVE journal
must never be used for sample data. New audio storage ownership and firmware
update retention therefore need separate investigation and proof.

## Next physical milestone

1. Stage AA `CONNECTED` reported by *actual FM-1_790*.
2. Identify an owned durable audio allocation or an alternative verified
   lifecycle, ensuring boot, project journal, OTA, stock VM and sample ROM safe.
3. Firmware advertises **read-only BBX1 capability** before any asset writer.
4. Write/readback one disposable sample with interrupted-write recovery;
   then add B/C, kits, FM .syx and synth-bass preset banks.

Long-recording A/B/C slice points remain a planned Companion feature
following proven data transport; Stage AA does not redesign waveforms.
