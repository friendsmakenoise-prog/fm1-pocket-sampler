# FM-1 Stage T — actual compact project save/load firmware integration

**Review-only firmware target FM-1_787. DO NOT FLASH.**

- Based on physical, hardware-tested Lean50 `FM-1_785`, pinned source and firmware SHA.
- Replaces Stage P's **unused raw-sector journal** link, not stacked with it.
- Imports Stage S `bbp2_encode_sections` and `bbp2_rehydrate_inplace` into firmware, with `BBP2_EMBEDDED_MINIMAL` to omit unused standalone host interfaces.
- The HOME tap SAVE and hold SAVE hooks remain working RAM actions even with no backend.
- When a separately authorised backend is eventually provided, SAVE can encode Stage D's already-packed sections into existing `bb71_record`, call the storage callback, and reconstruct BBP1 into that SAME record for USB Companion. A dense song uses original BBP1 without increasing size.
- LOAD receives a record into existing BBP1 buffer, uses scratch arrays and exact CRC/bank checks to restore normal BBP1, then passes to the complete Stage D musical validation/replay.
- No manufacturer VM IDs, NOR sector, SYS/OTA, USB update, `syscfg_write`, or flash erase/write callbacks are assigned. The compiled `#error` guard prevents direct authorisation without changing and re-auditing source. Project data **does not** persist across power-off in this review build.
- BBP1 header retains legacy bank SHA for compatibility with FM-1_785; the signed correct-sample identity migration remains open before swapping sample banks.
- `bbp2_compact.c` small static helpers renamed with `bbp2_` prefix for inclusion in the main C TU, avoiding C symbol collisions.
- No extra project-sized static buffer; actual JouLi (JieLi) size and RAM are **unknown until built** on the user's Mac. Mandatory guard: 16KiB free app tail, default verified RAM guard, protected ROM samples and boot.

After `bash scripts/build-beta899-fm787-macos.sh`, upload `hardware/ac791n/build/Beta899_FM787_Compact_Link_Review_Bundle.zip` or the exact STOP/traceback. No firmware installation unless independently audited and a functional value justifies it.

## Host validation performed before Mac package delivery

- 19 Stage S native groups (800 authenticated restore cases), twice with ASan/UBSan.
- 6 pinning/reversibility/storage-gate tests.
- 24 assertions against the actual Stage T C bridge, including simulated backend SAVE/LOAD, BBP1 fidelity, restored BBP2, dense fallback, corrupted records and bank identity mismatch, repeated under ASan/UBSan.
- Both bridge callbacks remain NULL in the candidate and only simulated callbacks are assigned by host-only tests.
- Final compiled firmware size and firmware binary marker tests require the user's original Mac JieLi toolchain and pinned stock/reference images; no such firmware was generated in the test container.
