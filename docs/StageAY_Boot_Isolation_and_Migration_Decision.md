# Stage AY / FM-1_802 — Controlled boot-isolation candidate

**Safety status:** Built for **offline review only**. **NO FLASH**, NO NOR writes, NO manufacturer VM writes. The known-working hardware baseline remains **FM-1_793**. FM-1_795 previously failed to boot; the root cause is not established.

## What has materially changed from FM-1_801

The same three single-copy phrase slots remain in the firmware package: B `0x5A000..0x6CFFF`, C `0x6D000..0x7FFFF`, A `0x80000..0x92FFF`. The proposed pool is intact and each original 76,800-byte audio sample remains once. A/B/C flash erase/program permissions are still physically locked.

**Differential firmware control:** Build FM-1_802 from the *exact* compiled source used for FM-1_801, but replace `bbah_phrase_code()` with a constant mu-law silence value (`0xFF`), replace `stageaw_xip_read()` with an unconditional read-denied stub, and compile out the foreground sample CRC tick. Synth, drum, sequencer and UI code are left intact. *Phrase playback is deliberately disabled.* This is not a musician-facing release.

**Differential packaging control:** Link the diagnostic normally with JieLi, but **pad its shorter `app.bin` to the exact FM-1_801 app-file length (333,284 bytes)**. Keep the `app_area_head` length 333,955 bytes, original FM-1_801 `cfg_tool.bin` physical location `0x55704`, JLFS file offsets and lengths, A/B/C partition bytes, boot bytes, VM descriptor, and other seven UFW members **byte-for-byte unchanged**. Only app.bin content and its app/top CRC fields change; the outer UFW CRC wrapper and firmware identity are updated. This is enforced by a real decrypt/re-encode/diff verifier; the packager fails closed on unexpected changes.

Why: a successful *future separately authorised* FM-1_802 boot would provide evidence against the theory that the shortened JLFS geometry alone prohibits boot, because the sample-read logic is absent. A failure would narrow the investigation toward packaging/bootloader/linking, though not prove one specific root cause. No hardware conclusions are drawn from offline CRC passes.

## Why restoring FM-1_793's cfg layout is not a simple fix

The original `cfg_tool.bin` begins at physical `0x920DC`; it occupies part of the 4KiB erase sector `0x92000..0x92FFF`. That sector is currently owned by the proposed A slot. Putting cfg back there would allow an A replacement to erase boot/configuration data. **Forbidden.**

The original full `app_area_head` checksum covers the sample positions. Modifying just one byte of sample audio changes that CRC16. During a partial erase or interrupted upload, the top-level app-area checksum would be wrong on next boot (if checked by the loader). A final compensating CRC byte does **not** make the partial-write phase safe. Moving the sound pool down by one sector would reduce code reserve below 16KiB at current application size and would not solve this checksum coupling. The new pool must remain *outside* an immutable, boot-verified checksum domain if writes are ever enabled.

The Stage AY constraint report reproduces and enforces these facts using actual decrypted FM-1_793 and FM-1_801 images. This is a decisive rejection of an unsafe shortcut, not a proof of which loader policy caused the previous failure.

## Build gates and intended evidence

1. Authenticate the original FM-1_793 bundle and the exact FM-1_801 firmware by SHA-256; run source lock and corruption regression tests.
2. Re-run the existing A/B/C NOR simulation and full BBX1 transfer regression (24,098 existing assertions).
3. Cross-link a real FM-1_802 diagnostic application; enforce RAM, original boot stub, 16KiB reserve and exact compiler-identity counts.
4. Rewrap it with **the same physical JLFS geometry as FM-1_801** and generate a byte-diff ledger.
5. Verify no sample sector, cfg, VM entry, outer UFW member or boot-region byte changed; reject all other mutations.

Read `StageAY_Link_Report.json`, `StageAY_Package_Report.json`, and `StageAY_Boot_Risk_Decision.json`. Mac reports and `FM1_BBoy_StageAY_FM-1_802_BOOT_ISOLATION_DO_NOT_FLASH.fwsc` should be uploaded for independent review.

## Eventual test (NOT approved by this ZIP)

A controlled boot-only trial would require **explicit separate user approval for a specified firmware SHA**, a known-working recovery image and M-UPGRADE recovery path, verified backups, and clear acceptance/recovery steps. Do not attempt physical erase/program/sample replacement. If such a test is later approved, the diagnostic sound tracks A/B/C will be silent by design; the important observations would be power-on, UI, controls, nonphrase audio, USB presence and ability to enter recovery. No success can be promised without hardware evidence.

## Current limitations

- FM-1_802 does **not** fix or prove the bootloader's acceptance of the new layout.
- It does **not** enable Companion sample replacement.
- The static source-transform fixture tests can run here; the authoritative linked application requires the user's JieLi Mac environment.
- FM-1_801 has **not** been boot-proven; absence of A/B/C reads isolates one variable but is not a complete bootloader emulator.
- Restoring original cfg geometry plus CRC is rejected for live swapping because it couples mutable audio with boot integrity.
