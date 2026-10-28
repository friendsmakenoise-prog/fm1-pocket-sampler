# Stage AE — Sample A hot-swap engineering findings

**Physical evidence:** Companion v0.14.37 reports 2,400 acknowledged data chunks / 76,800 bytes / full CRC, using FM-1_791. This verifies the receive/acknowledge link only. The firmware explicitly refuses `ACTIVATE` and never writes new audio.

## Critical transaction-safety correction

The Stage AB source's `bbx_a_scan()` reports `BBX_A_NONE` for any combination of slots with no fully valid header+CRC. That is appropriate for ROM fallback, but **not** sufficient for write authorisation. A failed upload and a foreign, occupied VM slot can both look like `NONE`.

Stage AE adds a separate pre-erase ownership test: when selecting an inactive slot, either verify a full BBX1 header **and** 76,800-byte payload CRC, or verify **every byte** of the complete 77,824-byte slot is `0xFF`. Otherwise return `BBX_A_FOREIGN` with zero erase operations. Note that this is still only a **data-integrity safeguard**, not a manufacturer's permission to use the sectors. A failed interrupted upload will be quarantined and may require a future authenticated reclaim operation.

## Proposed layout, still NOT authorised

- Project journal 0xA0000..0xA3FFF: experimentally working on FM-1_791, but within OEM VM.
- Sample A copy 0: 0xA4000..0xB6FFF (19 sectors).
- Sample A copy 1: 0xB7000..0xC9FFF (19 sectors).
- Both copies plus project journal consume 172,032 bytes of the 352,256-byte (344KiB) OEM VM area. They do not establish OEM ownership. Historical blank sectors are insufficient.
- 2-slot A alone cannot be multiplied across A/B/C within the OEM VM allocation. A flexible common audio allocator, smaller redundancy strategy, or different verified storage approach is needed.

## Firmware headroom

The exact linked FM-1_791 app is 565,168 bytes against the 581,564-byte slot; 16,396 bytes remain, only 12 beyond the protected 16KiB reserve. The 153 strings marked `used` total 3,449 bytes in linked image. This provides an *upper-bound diagnostic footprint*, not a safe optimisation claim. Any future source trim must preserve/revalidate all inherited app/source markers and prove the new linked image's sample bank, 50 voices, boot and project journal are unchanged.

## Scope

No changes to current `FM-1_791` image, no physical sample writes, no automatic new firmware update, no Companion changes. Source-only host checks run on a Mac using `cc`; the read-only app-footprint script uses an exact firmware SHA and review bundle.

## A/B/C capacity trap exposed by the exact address geometry

Only **69 four-kilobyte sectors (282,624 bytes)** lie between the end of the existing project journal at `0xA4000` and the OEM VM boundary `0xE9000`. Four fully redundant 5.33-second audio slots (three active samples plus one shared staging slot) would require **4 × 19 = 76 sectors (311,296 bytes)**, so the attractive 3+1 fixed-slot design **does not fit in this contiguous window**. We must support variable lengths, reclaim a separately proven region, or use a different allocation strategy. An unrelated SLOOP firmware's map is not an allocation grant for B-Boy.
