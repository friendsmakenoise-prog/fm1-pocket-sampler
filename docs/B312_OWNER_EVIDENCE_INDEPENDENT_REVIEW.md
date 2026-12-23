# B312 — independently verified owner archive (23 December 2026)

**Owner file:** `B312_ABI_SAFE_CPU1_READINESS_SOURCE_REVIEW_ONLY.zip`  
**Outer SHA-256:** `da373cacba0d5c692f6b4c2eeaee26e50779c25043babb6160004232865727f9`  
**Disposition:** **PASS: source-only ABI and scheduling review.** This is NOT a native JieLi build, target timing measurement, physical audio improvement, or permission to flash.

## Independent inspection

- ZIP integrity: **9 unique safe entries**, no corrupt members; no `.fwsc`, `.elf`, or firmware binaries.
- The owner-generated `receipt.json` records `guards_pass=true` with B307/B310/B311 exact parent SHA pins and two-core evidence counters. These parent archives are *not embedded* in B312, so their contents cannot be independently re-examined from this upload alone; B312's pinned-runner verification is recorded, not independently substituted.
- Inverse source transform: remove B312's external probe declaration, gated voice-1 render and variable post-join loop start. The reconstructed **B307 original renderer** independently hashes to `fe407bb019b196659e04a11abb43c119a8d770c8f1649e97724cffe5af6718e4`, exactly the SHA-pinned B307 source header. `b250_link` retains the **original five fields**, with no added callback fields. Source shape is unchanged; the 32-bit native symbol size of `link=20` bytes is supplied by the owner's pinned B307 receipt.
- Independent C compile and execution, separately from the Mac logs: both `cc -std=c11 -O2 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all` and a debug `-O0 -g` build completed and ran with exit code 0. Both printed `PASS B312 57 ABI-safe host handoff cases, fail-closed budget, digest and fault routes`. **57/57 PASS**.
- Independently re-evaluated all **16** synthetic budget scenarios: **6** permit second pre-join FM voice, **10** reject it, matching the reported predicate outcomes **16/16**. These are assumed costs in model ticks, **not measured** on the FM-1.
- The read-only gate refuses ambiguous or missing state: no active worker, fault/stale/invalid sequence-inverse, current-job ACK already reached, missing WCET/reserve, worker deadline at or beyond 24,000, audio-half deadline at or beyond 120,000, and cost overflow. It includes unsigned timer wraparound examples.
- The nine-case musical emulator is **not run** in this B312 bundle. There is **no actual native `b312_probe_pending()` implementation**; the prototype intentionally cannot form a runnable target image.

## Musical/hardware status

- Installed **FM857** unchanged.
- Owner confirmed **Sample C transferred successfully** after Web Companion 0.3.35 fix.
- When Sample C plays alongside the existing project, the device clips/distorts heavily. The current archive does *not* distinguish amplitude overload from missed audio deadlines. Avoid claiming a CPU performance fix.
- B312 is the correct review-only successor to B311: **do not link B311's 28-byte structure against the native 20-byte transport object.**

## Exact next engineering gate

1. Extract the matching B307 transport implementation and record the **real hardware TIMER** access and CPU1 mailbox field/update sequence (with native address and memory-order audits). No user firmware changes yet.
2. Implement/compile a new **read-only** snapshot-only `b312_probe_pending()`, preserving the exact transport ABI and original worker/half guards. Keep the second-voice WCET disabled (zero) until a conservative worst-case value and all join/probe/interrupt reserves can be measured and justified.
3. Link and audit native RAM/stack/flash/9 hooks, then rerun paired two-core 9-case audio/state/ACK/digest/fault emulator acceptance with the actual native callback.
4. Make a measured, rollback-safe FM-1 test candidate *only after* all gates have passed. Compare identical project playback at low and original gain, document `FMUS`, `TOT`, `LATE`, `FLIP` and the selected filter.

**No FWSC or flash approval arises from B312.**
