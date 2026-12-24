# B317 — exact raw TIMER hex telemetry compactness preflight

**Date:** 24 December 2026  
**Input:** independently accepted B314 owner archive and B316 eight-variant STOP.  
**Status:** experimental **source-only**, native PI32v2 output and 9/9 dual-core emulator **not accepted yet**. Never flash. FM857 remains installed.

## Why B316 stopped safely

The exact owner's B316 review ZIP has SHA-256 `8ee647e90eda960cee372531d213088654c41c7f4017c843f56346215b2a3b2d`, **163 intact, nonduplicated entries**, eight native AUTO/filter ELF pairs and no firmware. The current saved FM857 program is **185,180 bytes**, B314 original diagnostic program **185,368 bytes**, and the smallest B316 alternative **185,296 bytes** (`oz_shared_footer` / `oz_shared_retire`). All other candidates were larger. Native parent **182,360 bytes** is byte-identical to exact B313; nine original calls remain correct and zero bytes outside those patches changed in the native prefix. The 188 suffix bytes would be overwritten by B314: **141 are not erased FF**, so they must stay protected.

**Remaining saving required: exactly 116 bytes**. B316 did not reach the emulator or create an FM858 FWSC; do not infer any nine-case acceptance for its eight unqualified variants. The 16-byte decimal divisor table and multi-step decimal formatter within B265 are promising candidates for trimming, without touching CPU0/CPU1 synthesis or any audio feature.

## Display change proposed for the compact B317 trial

The accepted B314 `C0PK` raw TIMER value in 5-digit **decimal** is replaced *only if a candidate can pass all subsequent checks* with **`C0HX`** at the same x75/y220 footer position and five **hexadecimal** digits at x114/y220:

- `C0HX 00000` through `C0HX FFFFF`: exact raw first-voice CPU0 peak TIMER ticks in **base 16** (0 through 1,048,575 ticks), not measured microseconds. Convert `int(value,16)` to decimal if needed. The hex label deliberately prevents passing the number off as decimal.
- `-----` before a counted first voice; `OVER!` for any raw TIMER peak above `0xFFFFF`, without saturating to a made-up value.
- Existing `FLASH`, `WORK`, `AUDIO`, `POWER`, `SING` state labels remain unchanged. The `WORK` reason numeric code is also shown in **hex**, e.g. code 11 becomes `0000B`, not `00011`, but denotes the exact same code.
- The original `FMUS` x144/x185 value and CTL/OPS/MIX/TOT/LATE/FLIP counters remain; the two UI strips update only at B314's original bounded approximately one-second TIMER-phase cadence. This is not a TIMING calibration and adds no audio-callback drawing, CPU1 mailbox writes or new RAM.

The alternative formatter operates on 20 bits with **5 right shifts/masks**, no divisor table, divisions, loops with variable completion time or target software division helper. It uses a caller-owned six-byte stack buffer only for a valid value, and ROM sentinel strings `-----`/`OVER!`.

## Reversible source experiment: one consolidated native pass

B317 reuses the exact accepted B314 source SHA-256 `dc4137cac443bc6f55d30cff7d2227873cd0cfea517d7f0c7693a5f005e9bbbe` and original B314 header SHA-256 `5c252056698a51de2bb40c38edc55777a44d53b9b5d02230869a21ddbbd4d755`. The only allowed source changes are replacing the *footer UI function* and, for specific variants, adding a C `noinline` attribute to the unchanged `launch()`, `quiet_music()`, `writer_active()` or `perf_page()` helper. All musical DSP, CPU0/CPU1 transport, resonant filter math, original mailbox, RAM and flash layout remain unchanged. A text-inverse assertion proves the original C source is recoverable byte-for-byte.

One Mac run tries up to twenty-one native `-Oz/-Os` display-only variants and prints each actual linked byte count. **Any candidate longer than 185,180 bytes STOPS at the size gate**. Only if it fits does the runner invoke the real 9-case emulator against accepted B313 and compare all 45 audio/voice/drum/gain/nonzero hashes, including digest fault. Only if those match does it invoke B315's exact source-authenticated FM857 wrapper with UFW/JLFS/SFC CRCs and protected banks. At no point is an unverified candidate sent to the device.

## Additional size-saving variant: original FMUS call sites stay original

The native B313 parent has four calls into the old performance footer hook; the positions at **x144 and x185** are the original `bb903_text` FMUS label and value. In an additional, fail-closed subset of the B317 native variants, those two **original machine CALL instructions** are intentionally preserved, rather than redirected to a new overlay whose only action is to call the same original `bb903_text` routine. This removes the redundant pass-through code and keeps FMUS rendering byte-for-byte identical to the native parent.

For these variants the candidate program has **seven redirected original hook sites and two verified original FMUS calls**. All **nine** original locations are still checked against the exact B313 parent, and an independent manifest records the two preserved calls and all remaining modifications. It rejects any target bytes outside the original nine four-byte hook windows. The other existing B317 variants keep all nine redirected calls as before. No musical or diagnostic feature is omitted in either case.

## Source/portable C acceptance

Mac and Linux CI must both compile the actual hex formatter and C screen logic with strict warnings and UndefinedBehaviourSanitizer, then verify **all 1,048,576 representable 20-bit raw tick values**, both no-data and over-range sentinels, every one of the **4,096 wrap phase** starting positions, and all six state labels, FMUS passthrough and WORK reason code. A GitHub source-green check is not native toolchain acceptance; the native assembly size and emulator are still owners' Mac build responsibilities.

## Proposed single offline Mac command (do not use before the source tests pass)

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b317-hex-timer-overlay-compact-review 2>/dev/null || git switch --track origin/feature/b317-hex-timer-overlay-compact-review
git pull --ff-only origin feature/b317-hex-timer-overlay-compact-review
python3 -m py_compile scripts/beta317_hex_timer_compact_pretrial_review.py && python3 -m unittest discover -s tests -p 'test_beta317*.py' -q && python3 scripts/beta317_hex_timer_compact_pretrial_review.py
```

Expected **review-only** ZIP: `B317_HEX_TIMER_COMPACT_FM858_FWSC_REVIEW_ONLY.zip`. On STOP it provides all actual native sizes and errors. On PASS it contains an immutable SHA-checkable FM858 firmware wrapper explicitly named `DO_NOT_FLASH` **for independent B318 binary audit only**.

**Hardware approval is still blocked** until independent binary/flash audit, Companion FM858 compatibility, actual project/sample/DX7/drum backups and restorable FM857 firmware are verified. The saved FM857 firmware's sound sectors are NOT proof of the device's current custom NOR contents. No physical timing, clipping cure or dual-core performance improvement has yet been demonstrated.
