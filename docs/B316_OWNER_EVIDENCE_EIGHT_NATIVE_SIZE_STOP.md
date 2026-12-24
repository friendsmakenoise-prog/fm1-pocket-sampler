# B316 owner archive independent assessment — 24 December 2026

**Owner ZIP:** `B316_COMPACT_FM858_TIMER_NATIVE_FWSC_REVIEW_ONLY.zip`  
**SHA-256:** `8ee647e90eda960cee372531d213088654c41c7f4017c843f56346215b2a3b2d`  
**Disposition:** **NATIVE EIGHT-VARIANT SIZE MATRIX COMPLETED; STOP ON PRESERVED FM857 EXECUTABLE SIZE.** No emulator and **no FM858 FWSC generated**.

## Independent input review

- ZIP CRC clean, **163 distinct entries** and no `.fwsc` member.
- Receipt: `guards_pass=false`, `emulator_cases_passed=0`, `firmware_generated=false`, `flash_approved=false`, `device_access=false`, `hardware_trial_approved=false`.
- FM857 program allocation was **185,180 bytes**; B314 diagnostic candidate is 185,368 bytes. The 188 bytes immediately after FM857's executable have **141 non-FF bytes**; slice SHA-256 `89621fe0af1afd50b0cd0c1f1ecdca9a4c1f0d97b650ab1490d6e087edb23bb6`. It is not permissible to overwrite them merely because the app-to-first-bank margin is large.
- Eight physically compiled PI32v2 review ELF pairs present. Independently inspected all eight AUTO/filter ELF sections: no new allocatable RW data/BSS. For **every** variant, the original **182,360-byte CPU0/CPU1 parent** is bit-identical, SHA-256 `e615a4f60435548b6190b8148f862c2cace57a1dd7e71317c983540ad9c8079e`; native reviewed program differs from this parent only in the **nine original four-byte CALL instruction windows**, and each recorded patch has the correct before/after bytes. Twenty-seven changed bytes total for every variant, with zero outside the permitted 36-byte window set.
- No variant reached the strict original FM857 size ceiling, so B316 **correctly skipped all nine-case emulator runs** and did not attempt FWSC packaging. Native compilation and call-patch integrity alone are insufficient to accept any candidate.

## Eight exact native application sizes

| Variant | Native bytes | Over FM857 | AUTO bytes | Filter bytes |
| --- | ---: | ---: | ---: | ---: |
| oz_original | 185,344 | 164 | 2,756 | 228 |
| oz_retire_once | 185,344 | 164 | 2,756 | 228 |
| os_retire_once | 185,368 | 188 | 2,780 | 228 |
| oz_shared_footer | **185,296** | **116** | **2,708** | 228 |
| oz_shared_retire | **185,296** | **116** | **2,708** | 228 |
| os_shared_retire | 185,312 | 132 | 2,724 | 228 |
| oz_bcd_retire | 185,328 | 148 | 2,740 | 228 |
| os_bcd_retire | 185,340 | 160 | 2,752 | 228 |

The source was explicitly restricted to display/review-only syntax changes, never to audio DSP/voice scheduling/filter coefficients. Largest actual saving was **72 bytes**, short of the required **188** by **116 bytes**. The alternate 17-bit BCD formatter is 32 bytes larger under `-Oz` than the four-unit subtraction formatter for the shared footer.

## Further source-level optimisation opportunity

The smallest PI32V2 AUTO ELF has 2,708 bytes of text, including a **286-byte `b265_footer`** method and 16-byte decimal divisor table; `b265_poll` is **1,544 bytes**. Instead of removing features or weakening B315's real non-FF boundary, evaluate a distinct, reversible **five-character hexadecimal** reading (`C0HX`) to show the exact unscaled 20-bit CPU0 peak TIMER value, with overflow `OVER!` and no-read `-----`. Hex extraction is shifts/masks and could remove a substantial decimal-renderer code path. This is **not yet proven to save the remaining 116 native bytes**. Any new branch must test every represented 20-bit value, keep original status labels and FMUS, link the original parent/9 patches, fit 185,180 B, and **only then run the nine-case emulator and protected FWSC gate**.

**Device:** FM857 installed, Companion unchanged. No physical TIMER timings, current NOR data readback, Companion FM858 acceptance or permission to flash.
