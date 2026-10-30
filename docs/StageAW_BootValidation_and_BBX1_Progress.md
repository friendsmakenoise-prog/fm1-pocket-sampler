# Stage AW — bounded validation and source consolidation

**Status: host-tested source; Mac JieLi link pending. DO NOT FLASH.**

Stage AV / FM-1_799 is the parent. Its application is 332,740 bytes and
contains one unified three-slot BBX1 receiver and one transaction engine.
The 57-sector phrase pool is A at `0x80000`, B at `0x5A000` and C at
`0x6D000`, each holding a 1024-byte header + 76,800-byte G.711 μ-law audio.
The first pool sector starts at `0x5A000`; Stage AV's remaining margin beyond
its 16 KiB reserve is only 2461 bytes. Stage AW's actual linker decides fit.

## Concrete change

Stage AV's `stageav_validate_boot()` traversed all 230,400 bytes after initial
SFC identification. Stage AW removes that monolithic startup traversal. The
foreground `bbx_receipt_service()` executes `stageaw_validation_tick()` only
when `flash_ok`, not `recovery_mode`, and the sequencer/preview/notes/audio
are idle. One tick performs at most one 20-byte header read plus one 256-byte
sample page read. The shared production `bbau_crc32` checks the complete
76,800 bytes before setting a playable flag. Malformed headers, read errors
and CRC mismatch keep the corresponding phrase ineligible for playback.
The 20-byte header is checked against the existing length, version, sample
rate and magic constants, and the CRC is computed over exactly 300 pages.

A brief validation delay at startup is a deliberate trade-off. Because the
foreground service does the work, timing is dependent on the normal-loop
cadence and quiet periods; no wall-clock completion time is guaranteed.

## Read-only Companion contract

`0x16`: old Sample A validity.
`0x17`: valid slot mask (bits 0..2), **not a write permission**.
`0x18`: slot = current validation slot (0..3); `index` bits 0..2 are the
verified mask; bits 3..5 are the failure mask. Status remains LOCKED.
The new `companion/bboy_abc_readonly_status.py` only builds/decodes the
protocol: it cannot contact a real device or grant authority.

## Known constraints, not solved here

- The FM-1_795 failed to boot; the real root cause is still unknown. Moving
  cfg_tool.bin, changing JLFS app-area coverage, sample XIP configuration
  and the added boot validation all remain candidates.
- Manufacturer-managed VM begins at approximately `0x93000`. No writes to
  this range have been authorised. The FM-1_790 project journal overlaps VM.
- Sample A/B/C NOR writes are compiled **OFF**. `stageaw_locked_erase` and
  `stageaw_locked_program` return failures; all backup/project/replace
  authority is zero. Stage AW does not test physical flash safety.
- A full OTA update may not preserve a separately written phrase pool. This
  requires a proven update/recovery policy before device deployment.

## Next engineering work

1. Reconcile the app/`cfg_tool.bin`/JLFS boot layout with evidence from the
   known-working FM-1_793 image and loader; test on physical hardware only
   with explicit fresh approval and recovery image ready.
2. Bind backup authority to an independently verified Companion project
   manifest and on-device project state. Preserve **Back Up & Replace / Replace
   Anyway / Cancel** for phrases, blank project initially.
3. Then implement and separately approve bounded physical NOR callbacks;
   never accept authority claimed solely by an incoming BBX1 packet.
4. Continue drum-pad one-copy asset ownership and DX7 50-voice bank loading.
