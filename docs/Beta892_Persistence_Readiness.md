# FM-1 B-Boy Beta 8.9.2 — Persistent Project Saving, Stage J (host-only)

**Firmware is NOT updated. No permission to write the FM-1's SPI-NOR flash is added.**
This archive is an offline readiness checker and a synthetic two-copy NOR journal
model, *not* an installer or a live device writer.

## Why we are doing this
FM-1_783 + Companion v0.14.30 has demonstrated projects and FX surviving a
power-cycle **through a Mac-side .bboyproj**. Standalone saving requires storage
which the device is legitimately allowed to write, and evidence it will survive
future M-UPGRADE operations. We must not guess at flash ownership.

### What was already established
- At Beta 7.1 Stage G (FM-1_750), read-only hardware interrogation returned
  16,384 bytes of 0xFF at physical `0x93000..0x97000`, backed up to
  `~/Documents/FM1 B-Boy/StageG_Gap_Backup_750.bin`, SHA-256
  `0fbba07a833d4dcfc7024eaf313661a0ba8f80a05c6d29b8801c612e10e60dee`.
- Stock JLFS VM spans physical `0x97000..0xED000`; firmware package flash.bin
  ends at `0x93000`.
- Stage H warned that third-party SLOOP loaders scan the last 256 bytes of each
  4 KiB sector for update records. This **does not prove official OTA behaviour**.
- Stage I invented an **offline-only** format (`BBJ2`) which reserves those
  sector-end pages completely erased, leaving **7616 record bytes per copy**.
- FM-1_783 source explicitly disables the Stage G read service for performance.
  It still restricts conventional app flash writes to the OTA region.
- Beta 8.9.1 FM-1_783 Stage D uses `BB721_WIRE_CAP 7616u` and stores 78-byte
  FX mixer records, so any successfully encoded current RAM snapshot is within
  the guarded journal's nominal per-copy capacity. A real journal must also
  validate the BBP1 data and sample-bank fingerprint.

## New Stage J model
`hardware/ac791n/tools/beta892_persistence_model.py` is synthetic NOR only:

- 2 x 8192-byte logical copies; each uses two 4096-byte erase sectors
- 64-byte metadata header; 7616 bytes of segmented BBP1 payload
- Four 256-byte sector-end scan pages kept entirely erased
- 1→0 programming only; no page-boundary crossing
- Existing valid copy survives interrupted replacement / partial commit
- Generation selection, CRC32 and exact sample-bank fingerprint checked
- Bad/mismatched records rejected; never truncated

Tests exercise the full 7616-byte record, FX and legacy mixer sizes, torn
writes, corruption, sector boundaries, guard-page protection and generation
counter rollover. These are host-only tests and **do not establish hardware
compatibility or update survival**.

## Four Mac commands
```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta892_FM783_Persistence_StageJ_Offline.zip
python3 -m unittest discover -s tests -p 'test_beta892_persistence_gate.py' -v
python3 ./scripts/report-beta892-persistence-readiness.py
```

Output: `hardware/ac791n/build/Beta892_Persistence_Readiness.txt`.

Optionally, to inspect an actual saved song without sending anything to the
FM-1, run:
```bash
python3 ./scripts/report-beta892-persistence-readiness.py --project '/path/to/your song.bboyproj'
```

The report will say **BLOCKED** intentionally. Full firmware or stock loader
ownership evidence is necessary before any live write implementation.

## Protected baseline
Keep firmware **FM-1_783** and Companion **v0.14.30** installed. Don't delete
Mac-saved project backups. No sound-bank swapping or synthesizer-bank changes
are part of this patch.
