# Stage AC — real USB asset receive without audio writes

## Evidence inherited from hardware

- FM-1_790 standalone project flash SAVE/LOAD succeeds through physical power cycle; new project was also backed up to Companion.
- Companion v0.14.35 completed the live BB694 read-only USB capability handshake.
- Companion v0.14.36 reconstructed 2,400 BBX1 packets offline; 38 historically blank proposed audio-shadow sectors are **inside OEM VM** and have **no verified ownership**.

## New implementation

- `bbx_receipt_core.c/.h` is a small deterministic state machine driven by `ota_frame_get()`; the main loop invokes `bbx_receipt_service()` before the existing capability and OTA services.
- Only requests under `7D 42 42 02` are consumed. All other traffic, especially existing `7D 42 42 01` project messages and OTA commands, stays on the original router.
- BEGIN requires the exact Stage AB sample format. DATA requires 32-byte sequential chunks, matching session nonce, stopped transport, recent activity, valid 7-bit checksum and nibble encoding.
- VERIFY requires **all 76,800 received bytes** and matching CRC32. ACTIVATE is unconditionally `LOCKED`; no flash write, allocation or playback change.
- Receiver state holds a rolling checksum and offset, not the sample. This is deliberately a **receive-only electrical/protocol integration** step.

## Link safety

`build_beta903_stageac.py` reuses the complete Stage W linked-build chain, including the official stock wrapper, protected 16-KiB app tail, pinned ROM sample bank and 50 FM preset checks. It injects only a new `.c` include and one USB router condition; exact source reversal to Stage W is checked. It copies three explicit C source files to the generated directory before invoking JieLi. No updater or original OTA flash gate changes are allowed.

**Note:** The target may exceed its 16-KiB protected app tail. In that event the build **must STOP**, not silently borrow reserved space. A successful host test is not a successful JieLi link.

## After full link review

1. Audit FWSC/ELF and memory headroom before installation.
2. Add a Companion v0.14.37 sender that first checks explicit FM-1_791 identity, BBX1 CAPS, then waits for an ACK on each 32-byte DATA. No sample flash write or activation.
3. Physical USB receipt rehearsal while FM-1 remains stopped, followed by real project SAVE/LOAD regression test.
4. Only then pursue a separately allocated, boot-safe audio store and ISR-safe sample selection. The existing 0xA4000..0xCA000 window remains a **proposal**, not a writable entitlement.
