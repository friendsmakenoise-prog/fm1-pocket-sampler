# B314 owner upload — independent native display/emulator acceptance

**Date:** 23 December 2026  
**Disposition: PASS — B314 full offline native overlay/emulator gate. Review only; no FWSC or hardware flash permission.**  
**User-uploaded file:** `B314_OWNER_VISIBLE_TIMER_NATIVE_EMULATOR_REVIEW_ONLY.zip`  
**Whole-file SHA-256:** `cf02b5b73a1d80ef832093848df5445fadf68923ba689aa9f1148777eae2784e`

## Verified independently from exact archives

- ZIP structural integrity: **24 unique safe entries**, no corrupt entries; `receipt.json` reports `guards_pass=true`, `native_overlay_compiled=true`, `emulator_cases_passed=9`, `firmware_generated=false`, `flash_approved=false`. Native PI32v2 AUTO/filter overlay ELFs exist and were produced without compiler/link errors.
- Cryptographic source provenance: authenticated original B313 owner archive SHA-256 **`80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32`** and B308 reference SHA-256 **`52b338af242de8a3f00b5b3b28ce961bb6432b625dad8e3d3d86b7018c267862`**; these exact archives were available for direct, separate inspection.
- Native B313 parent **182,360 bytes** is byte-for-byte identical: `e615a4f60435548b6190b8148f862c2cace57a1dd7e71317c983540ad9c8079e`. Thus the **CPU1 64-byte mailbox at `0x01C1DB40`, CPU1 3,072-byte stack, `link` 20-byte ABI, five B313 diagnostic scalars and 5,856 bytes static RAM headroom** remain as verified in B313. This is provenance plus previously inspected native ELF; B314 did not rebuild the main ELF.
- Independently decoded all **nine** PI32v2 CALL operands from the B314 application and compared each to the documented source call address and linked destination. **9/9 exact**. All differences within the B313 native parent are limited to those nine four-byte call windows; there are **zero differences outside approved call windows**.
- New B314 rebased review-only application: **185,368 bytes**, SHA-256 `31fdf5640117b1aa5291557f23225e924649eb8f97b058580c4f26c755e451ca`. Protected flash gap before the sound bank: **166,600 bytes** (structural safety guard requires ≥4,096).
- Native display AUTO overlay: **2,780 bytes** of `.text` at `0x0202C978`; native resonant filter overlay: **228 bytes** at `0x0202D454`. Independent `readelf -SW` inspection of both emitted PI32v2 ELF files shows **only allocatable `.text`**; no newly linked static `.bss`, `.data` or allocatable read-write sections.
- Independently opened **all three** real emulator evidence archives: B308's accepted B307 reference, B313, B314. The **same nine named cases** (serial/parallel × 4/16 drums, retriggers and `parallel_digest_fault`) have `case_pass=true`; **45/45** audio, synth voice, drum voice, drum gain and nonzero-sample hash values match bit-for-bit across all three. Fault path retains expected `first_failure=6`.
- Independently compiled the **actual B314 `b314_telemetry.h`** from the ZIP in both strict C11/O2 with UBSan and C11/O0 builds. Both executables pass **100,000 exact five-digit outputs**, **4,096 possible 32-bit TIMER phase wrap start positions**, 20,480 total refresh-policy assertions and the invalid/overflow sentinels. No failure/undefined-behaviour diagnostics.
- Independent B313-to-B314 overlay C source diff: only new header and two B313 symbol declarations, one bounded footer refresh stanza and the four-hook footer replacement. Original `bb_audio_service()` call, auto power/quiet policy and CPU1 worker code remain unchanged.

## On-device display expectations — *not* yet physically verified

When a distinct, approved diagnostic image is eventually installed, **Synth → Performance** is designed to show `C0PK` at x75/y220, followed by the first CPU0 FM voice's **boot-lifetime raw TIMER tick maximum** at x114/y220. It shows `-----` before a counted first voice, `OVER!` if >99,999 ticks. The original **FMUS** label/value at x144/x185 are passed through, along with TOT/LATE/FLIP and other existing diagnostics. The original HPEK slot is intentionally repurposed. Source/font geometry and C formatter were checked; **actual display pixels, real refresh cadence and first-voice timing have not been tested on a physical FM-1**. TIMER frequency is assumed, not calibrated. The adaptive extra voice remains OFF, WCET=0.

**GH CI caveat:** latest GitHub Actions B314 Ubuntu host test succeeded; macOS runner job was **cancelled**, not a test assertion failure and not a CI Mac PASS. The owner Mac nevertheless ran the local B314 preflight and uploaded the completed native/emulator acceptance ZIP. Avoid representing the cancelled CI job as successful.

## Required next engineering gate

**B315:** separate packaging and static audit for a diagnostic firmware *only*. Before asking the owner to flash anything, verify the exact current FM857 image and stock/rollback inputs, distinct firmware identity, wrapper and all CRCs (UFW/JLFS/SFC), preserved BOOT/VM/PRCT/journal and NOR sample banks, complete-project/sounds backups, power-loss recovery risks, program flash size and a rollback candidate that is actually in hand.

A B315 build artifact is **not** permission to install it. No flash operation, USB sample write or Companion server change was performed by B314. Current physical **FM857** stays installed; the mixed Sample C project distortion remains unexplained (audio clipping and/or processing deadline issues).

**This B314 archive closes the complete pre-hardware telemetry/source/native overlay/emulator gate.**
