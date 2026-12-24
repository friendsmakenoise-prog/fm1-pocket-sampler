# B316 — fit FM858 CPU0 TIMER diagnostic into the *existing* FM857 executable extent

**Date:** 24 December 2026  
**Status:** B315 failed safely on occupied application suffix. B316 source/host preflight awaiting full Mac PI32v2 candidate evidence. **No device access. No flash approval. FM857 stays installed.**

## The real issue

B315 owner archive `B315_FM858_TIMER_DIAGNOSTIC_FWSC_CANDIDATE_REVIEW_ONLY.zip` has whole ZIP SHA-256 `b11b5f68c88a119af82b06dbe76b213163396fce4d03abce07a45be2839ba8fa`. The STOP receipt says:

`STOP B315: B315 would overwrite nonblank existing FM857 app suffix bytes`

It contains only three files (receipt/traceback/README), clean ZIP CRC, **no generated FWSC**. Source inputs B314 (185,368-byte native app, nine emulator cases/45 hashes) and B304 (185,180-byte FM857 original code, independently audited by B305) were found by the owner Mac. The first 188-byte extension is **not all FF** in original saved FM857 firmware. There is no safe justification for overwriting it. The previous B315 hard STOP was correct and is **not weakened**.

The native first protected bank lies 166,600 bytes after the B314 app end, but that does **not** imply all application suffix bytes before the bank are free. This is why a bank-end-only size test cannot replace the hard **185,180-byte code extent ceiling**.

## B316 safety-preserving strategy

Rather than changing CPU0 synth, CPU1 drums, the 20-byte native transport link, the 64-byte CPU1 mailbox, filter algorithms or on-device storage, B316 explores **only program-code size of the existing display overlay**. All original protected flash data and the original FM857 executable boundary remain fixed.

The runner tries variants in this conservative order, stopping after the first full native and emulator PASS:

1. Original B314 C source, JieLi `-Oz` instead of `-Os`.
2. `-Oz` with **only** the original pure `retired_clean()` predicate compiled out of line instead of inlined, without changing its conditions.
3. Original B314 footer + out-of-line predicate with `-Os`.
4–6. Compact footer implementation with original six CPU1-state labels, coordinates, exact five digits, unchanged FMUS, full state/failure visibility and same bounded 24-phase redraw cadence; `-Oz/-Os` and optional shared predicate.
7–8. Same compact footer with a mathematically equivalent **17-bit, five-BCD-digit double-dabble formatter**, eliminating the original four-entry decimal-divisor table, with `-Oz/-Os`.

Every source transform is reversible against the exact B314 display source SHA-256 `dc4137cac443bc6f55d30cff7d2227873cd0cfea517d7f0c7693a5f005e9bbbe`. Only those permitted source expressions can change. Native ELF overlay link must still have no new static RAM and exactly nine native CALL hooks to original CPU0/CPU1 parent.

Any compiled program **larger than 185,180 bytes is rejected before emulator or firmware packaging**. No source-level/host simulated success is enough: a smaller candidate must pass the **actual nine-case dual-core emulator** compared with exact B313 source state (45 audio/voice/drum/gain/nonzero hashes, strict fault path).

Only then may B316 call B315's otherwise unchanged original FWSC wrapper/CRC-protection logic with the *actual compact candidate size*, authenticated B304 FM857 parent and separately independently decoded UFW/SFC/JLFS. Reuse the supplied physical FM857 and historical FM854 exact firmware bytes for any rollback plan; none is generated from speculation.

The original B315 script default remains the 185,368-byte B314 code and continues to STOP on its 188 non-FF suffix extension. B316 passes a verified smaller app length explicitly. The new resulting FWSC, if generated, is still named `DO_NOT_FLASH`.

## Cross-platform preflight

B316 CI builds and runs actual Mac/Linux C examples to prove the alternative decimal formatter outputs all **100,000 values exactly**, wraps safely for all **4,096** possible 32-bit TIMER phase start positions, and retains C0PK, SING, FLASH, WORK, AUDIO, POWER and FMUS/other performance readout semantics. These are **not** target native measurements.

The native JieLi compiler and true two-core emulator are run only by the owner Mac from pinned B313/B314/B304/B307 archives.

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b316-compact-timer-overlays-preflight 2>/dev/null || git switch --track origin/feature/b316-compact-timer-overlays-preflight
git pull --ff-only origin feature/b316-compact-timer-overlays-preflight
python3 -m py_compile scripts/beta316_compact_fm858_pretrial_review.py && python3 -m unittest discover -s tests -p 'test_beta316*.py' -q && python3 scripts/beta316_compact_fm858_pretrial_review.py
```

Expected **review-only** output:

`B316_COMPACT_FM858_TIMER_NATIVE_FWSC_REVIEW_ONLY.zip`

The runner prints **each variant's actual PI32v2 application byte count**, its STOP or PASS, and the upload path. The archive includes individual native build logs and any linked and accepted binary, plus the exact original FM857/FM854 reference firmware files **only if all gates pass**. If none fits, it reports the exact size budget deficit and emits no FWSC; no byte-ownership guards are waived.

## Remaining hardware-trial gate even after B316 PASS

Independent B317 binary audit of the *actual* new FWSC and original FM857 parent, including mutation guards, protected regions, real version identity and CRC. Existing current device A/B/C, drums, DX7 and project journals may differ from the saved FM857 firmware, so preserve and verify user sounds/projects **separately**. Companion Web 0.3.35 must be updated and tested for FM858 identity and full backup/restore compatibility before hardware. No audible crackle fix or actual 24 MHz TIMER calibration has yet been demonstrated. **Do not flash any B316 review artifact without separately approved immutable SHA and rollback.**
