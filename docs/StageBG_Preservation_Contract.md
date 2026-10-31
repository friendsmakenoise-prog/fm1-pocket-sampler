# Stage BG — exact scope, ownership and next hardware bridge

## Protected working FM-1_804

FM-1_804 has been confirmed on real hardware to SAVE -> power off -> hold SAVE
-> LOAD successfully, with working original A/B/C, synth, bass, drum engine,
sequencer, FX and USB receipt. Stage BG supplies only independent source modules;
**it does not patch or recompile the working firmware**.

The archive includes a copied Stage BF store core with **new explicit region
checks** in read, erase and program operations. The authorized sound region
`[0xA0000,0xD9000)` is disjoint from FM-1_804 project journal
`[0x97000,0x9B000)`; it does not touch firmware or bootloader sectors.

## BBX2 transport

SysEx body `7D 42 42 03 op nonceLo nonceHi slot indexLo indexHi count
[2x count nibble-packed bytes] checksum7`.

| Op | Hex | Semantics |
|---|---|---|
| CAPS | 0x20 | Read-only protocol capability |
| BEGIN | 0x21 | After independent confirmations, erase selected slot header sector; 4-byte expected audio CRC32 |
| DATA | 0x22 | 32 bytes; exactly 2,400 sequential chunks |
| VERIFY | 0x23 | Full stream CRC plus NOR readback CRC |
| COMMIT | 0x24 | Header written last; atomically marks sample ready |
| ABORT | 0x25 | Abort volatile session; previously erased slot remains invalid |
| READ_BEGIN | 0x26 | Full validation of stored slot before streaming |
| READ | 0x27 | 32-byte on-flash packet in reply, nibble encoded |
| READ_END | 0x28 | Validate full readback stream CRC |

Responses are F0 7D 42 42 03 60 op nonceLo nonceHi slot indexLo indexHi
status [0 or 64 audio nibbles] checksum7 F7. Normal ACK is 15 total bytes;
readback ACK is 79 bytes.

The existing 0x02 protocol remains RAM-only and **cannot address this core**.
The separate 0x03 namespace makes future UI buttons semantically clear.

## Host checks

Native code exercises three full 76,800-byte writes and reads, duplicate
packet recovery, a destructive-operation gate, preserving a dummy musical RAM
buffer, and an interrupted-upload scenario. Python checks encode and validate
ACK and READ packet formats. All are offline simulation.

## Required next integration

1. Verify the exact `FM-1_804` firmware lineage and preserve SAVE, JLFS/UFW,
   OTA service and recovery.
2. Introduce a **sound-region-only** JEDEC NOR RAM driver, with physical owner
   confirmation supplied by FM-1 UI (not forged by Companion).
3. Add a new USB service dispatch for prefix `0x03` alongside untouched
   existing receipt `0x02`; poll and feed watchdog during slow erases.
4. Build a controlled provisioning firmware with existing playable sounds as a
   **temporary migration fallback only**. Prove write + readback once on device.
5. Before removing embedded originals, prove M-UPGRADE's behavior for the
   three user sound sectors and provision or re-provision as needed.
6. Deliver final one-copy FM805/806-style firmware only after physical playback
   confirms the NOR XIP path and internal SAVE survives a power cycle.

No permanent factory duplicates and no silent feature removal are permitted.
