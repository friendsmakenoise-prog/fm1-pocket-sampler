STAGE AE — SAMPLE A STORAGE SAFETY HARDENING (SOURCE ONLY)
==========================================================
Physical FM-1_791 / Companion v0.14.37 have VERIFIED the 76,800-byte / 2,400-packet USB receipt.
That is NOT an active sample upload, ROM override or proof of VM allocation.

This patch fixes a dangerous edge case in the *offline* Stage AB dual-slot flash prototype:
Previously a failed/foreign slot with no valid header was indistinguishable from
blank space, and bbx_a_begin() could erase it. Now a transaction refuses to touch
a target slot unless its ENTIRE 77,824 bytes are blank, or its committed header
AND its entire payload CRC authenticate a known BBX1 sample. The first erase
happens only after that complete scan; the original ROM sample stays fallback.

Tests cover: >60 injected interruptions (Stage AB), foreign data in inactive
slot, corrupted valid header/payload, torn transfers, genuine A/B replacement,
strict address bounds, and read-only byte retrieval. Hardware compilation is
still blocked by BBX_STAGEAB_HOST_TEST gate; no NOR driver is connected.

IMPORTANT LIMITATION: A torn/failed new upload may leave uncommitted, unknown
bytes in an inactive slot. It is deliberately QUARANTINED on the next attempt,
not automatically reclaimed. We must design an authenticated interrupted-
transaction recovery scheme before activating hardware writes.

This also includes an independent, pinned FM-1_791 application-space report.
Actual app spare is only 16,396 bytes, 12 above 16KB protected reserve.
150+ used markers occupy some footprint, but blindly removing them breaks
inherited source and linked-app integrity checks. No reserve is relaxed.

NEXT ENGINEERING MILESTONE:
- Establish a defensible persistent audio allocation (OEM VM remains unowned).
- Reclaim real application code space with resource-gated build and unchanged musical assets.
- Implement bounded NOR write and audio-playback selector, with staged commit,
  readback and fallback, then validate using a fresh physical firmware audit.

INSTALLATION: None. DO NOT FLASH. This patch changes HOST PROTOTYPE SOURCE ONLY.
The exact FM-1_790 working save and current physical FM-1_791 remain untouched.

CAPACITY NOTE: From project journal end 0xA4000 to OEM VM end 0xE9000
there are only 69 sectors. 3 fixed 5.33s samples + 1 equally large
staging slot need 76 sectors. Next allocator MUST account for this.
