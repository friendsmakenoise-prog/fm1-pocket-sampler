# Stage AV: A-only → unified ABC receiver, FM-1_799

## Motivation
Stage AU linked **two A-only object files** (`bba_slot.o`, `bba_bbx1.o`),
while the ABC transaction engine existed only in host tests. The candidate
application had just 481 B beyond a 16 KiB reserve, so another new protocol
implementation would have consumed capacity without removing the old one.

## Changes
1. `bbau_onecopy_tx.c/.h` own their CRC32 implementation and operate on all
   three 19-sector slots. Manufacturer VM begins at `0x93000` and is never
   included in the permitted bounds.
2. `bbav_bbx1_abc.c/.h` consume the *existing* BBX1 0x10–0x15 wire format;
   `slot=0/1/2` selects A/B/C. The nonce, order, 2400 × 32-byte DATA, verify,
   commit, abort and timeout guards are preserved; session cannot change slot.
3. `stageav_storage_bridge.c` retains 0x16/0x17 read-only replies and calls
   only the new receiver, but compiles **no erase or program implementation**.
4. The real generated firmware source uses one `bbau_validate` CRC validator
   for A/B/C at startup, after serial flash comes online.
5. Link only `bbau_onecopy_tx.o` and `bbav_bbx1_abc.o` (plus CRT, app and FM
   DSP core), rather than `bba_slot.o` and `bba_bbx1.o`.

## Tests and limits
Host regression proves a full A/B/C upload in a simulated NOR, no destructive
start when write authority is zero, overwrite of only B, failed page programs,
interrupted upload and a slot-bound nonce. The device source sets both the
actual write gate and backup/blank-project policy to zero, independent of
MIDI traffic. The Mac JieLi build proves the actual linked size and RAM; the
package test checks boot bytes, 3 original audio SHA-256 hashes, UFW/JLFS
checksums and absence of duplicate phrase arrays.

**These are not hardware-verified swaps.** The single-copy layout derived in
Stage AU still has an unresolved device boot-compatibility issue, and no
physical NOR write adapter or verified project backup authority is enabled.

## Further space savings
Moving all drum sounds out of application could reclaim ~188,498 B of linked
ROM, but **cannot** be treated as free flash until a safe, writable sector
allocation exists. Shared variable-length drum packing and preserving active
16-pad mappings require separate design. Don't strip active DX7 lookup tables,
sequencer undo, LCD renderer or FX merely to satisfy a build budget.
