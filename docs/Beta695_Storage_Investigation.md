# B-Boy Beta 6.9.5 — Offline Storage Investigation

**This is NOT a new firmware image.** Your hardware remains on the successfully tested Beta 6.9.4 (`FM-1_991`). We are examining exactly what the pinned V15 and independently audited Beta694 FWSC packages contain *before* considering any additional hardware flash reads or writes.

## Purpose

- Enforce pinned SHA-256 identities for stock V15 and the audited Beta694 FWSC.
- Verify protected sidecar files and stock boot/config head are preserved.
- Decode the stock application's JLFS metadata and compare every changed decrypted byte against the original app slot and CRC headers.
- Record declared VM/BTIF/USR/key_mac reservations, nested regions and the OTA write-gate overlap.
- Explicitly keep writable sample capacity **UNKNOWN** (0 bytes authorised). Firmware app tail/headroom is not additional sample storage.

## Why an offline-only checkpoint?

A stock FWSC's `flash.bin` contains **0x93000 bytes**, while the stock VM's projected physical reservation begins at **0x97000**. The actual VM contents of the *running device* are therefore **not present for inspection** in the input FWSC. We can verify metadata but cannot honestly claim empty/writable VM sectors from a package image. The stock OTA gate `0xE0000..0xE5000` also overlaps the VM reservation, so it must remain protected.

## Safety

No connection to the FM-1 is required; scripts never open a MIDI device. No firmware is generated, patched, installed or flashed. On any input mismatch, scripts stop rather than attempt to recover or modify the known-good input.

## Expected outputs

These three reports are created inside `hardware/ac791n/build/`:

1. `Beta695_Storage_Map.txt`
2. `Beta695_Package_Comparison.txt`
3. `Beta695_Preflight.txt`

Send all three back for review. We will use the findings to decide the *next* safe bounded investigation step (SDK allocator ownership, non-destructive read policy, or a RAM-only transfer prototype). We have **not** approved persistent sample writes.

## Four Mac commands

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta695_Offline_Storage_Investigation.zip -d .
python3 -m unittest discover -s tests -p 'test_beta695*.py' -v
bash ./scripts/analyse-beta695-storage-macos.sh
```
