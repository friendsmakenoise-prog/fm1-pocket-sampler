# B312 — ABI-safe CPU0/CPU1 readiness probe, exact B307 source review

**Status:** review-only. **FM857 remains installed.** No firmware image, no device-access code and no approval to flash.

## Why B312 changes the B311 design

B311's pure host prototype passed 57 cases but appended a callback function pointer and a timing-bound field to the `b250_link` structure. In the **actual B307 native linked ELF**, the precompiled `transport.o` owns the `link` symbol at `0x01c1e8f8`, with a **0x14-byte extent (20 bytes)**. On the 32-bit target, B311's extended structure would have been **28 bytes**. Simply linking the B311 render header against that existing transport object risks reading beyond the allocated link storage. **B311 must not be native-linked as-is.**

The B312 candidate is generated from the exact SHA-pinned **B307** header instead, preserving the original five-field `b250_link` byte-for-byte. A new standalone, explicitly declared `b312_probe_pending()` point sits after the first CPU0 FM voice. When the probe returns **exactly 1**, one additional FM voice may run before the **unchanged** guarded CPU1 join. Any other result joins after the original first voice. No dispatch struct is extended, no existing DSP, digest, fallback, retirement, CPU1 mailbox layout or timing guard is edited.

**Important:** This is still only a review candidate. There is **no native implementation of `b312_probe_pending()` in the bundle**, so it cannot silently link or activate on hardware. A future implementation must be built into the exact transport source (or an ABI-verified equivalent) and independently reviewed. An unknown voice WCET (`0`) must always deny extra overlap.

## Pure read-only decision contract

`hardware/ac791n/review/b312/b312_probe.h` receives an immutable snapshot of:

- a wrap-safe TIMER timestamp and the original job and half start ticks;
- the exact in-flight job's CPU1 sequence and inverse, ACK and fault flag;
- current worker enabled, failed and inflight states;
- a genuinely measured **worst-case second FM voice time** and a nonzero reserve for callback, interrupt and join overhead.

It returns **zero** when the CPU1 job was completed, invalid or stale, worker wasn't active, fields were inconsistent, either budget expired, the sum overflows or timing bounds are missing. Otherwise, it can return one **only** when both the original 24,000-worker and 120,000-half limits have strictly more time than `WCET + reserve`.

The pure function does not read registers or synchronize CPU1 memory. Its snapshot acquisition is deliberately *not implemented*: the eventual native integration must prove correct SRAM visibility, `csync` ordering, stable sequence/ACK validation, and original `join()` authority. A snapshot alone is **not** enough to authorize a physical firmware release.

## Evidence sources and offline review

B312 requires three **exact** owner archives:

- `B307_CPU0_TWO_VOICE_OVERLAP_NATIVE_REVIEW_ONLY.zip` (native ELF, linked 20-byte link and source);
- `B310_CPU1_ACK_CPU0_GUARDED_JOIN_EMULATOR_REVIEW_ONLY.zip` (18/18 emulator, original ACK/join ordering);
- `B311_BUDGETED_NONBLOCKING_OVERLAP_SOURCE_REVIEW_ONLY.zip` (57-case host fixture and 16 synthetic scenarios).

The runner verifies their SHA-256 and ZIP integrity, checks B307's linked `link` extent, regenerates B312 source and confirms exact inverse equivalence to the B307 header, recompiles the independent 57-case C handoff test with sanitizers, validates ACK chronology from the actual B310 logs, and cross-checks 16 synthetic deadline scenarios. All generated artifacts are **source/test evidence only**; no FWSC, device or claimed physical timer measurements.

## Running B312 on the Mac

```sh
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b312-abi-safe-readiness-review 2>/dev/null || \
  git switch --track origin/feature/b312-abi-safe-readiness-review
git pull --ff-only origin feature/b312-abi-safe-readiness-review

python3 -m py_compile scripts/beta312_abi_safe_readiness_review.py
python3 -m unittest discover -s tests -p 'test_beta312*.py' -q
python3 scripts/beta312_abi_safe_readiness_review.py
```

Upload `B312_ABI_SAFE_CPU1_READINESS_SOURCE_REVIEW_ONLY.zip`, even if it reports STOP. If a pinned ZIP has moved, supply `--b307-zip`, `--b310-zip` and/or `--b311-zip` with the exact absolute path. Do not flash anything from B312.

## The next physical diagnosis (without conflating two different defects)

The owner verified **Sample C now restores on FM857**, but playback together with the existing loaded project produces **severe audible clipping/distortion**. This does not by itself establish CPU deadline loss: it may be signal-level saturation (multiple tracks adding), missed audio halves, or both.

Before approving any hardware timing build, compare the same musical passage with Sample C muted versus unmuted, and with the **sample / overall mixer gains reduced substantially** while other work remains identical. Note audible harshness, peak `TOT`/`FMUS`, `LATE` and `FLIP` and selected filter. **Do not change firmware, bank content, or reduce feature count as a permanent workaround.** If gain reduction resolves the distortion without changing timing counters, that suggests amplitude clipping; if crackling persists with lower gain and correlates with deadline counters, that supports CPU timing pressure. It can be a mixture.

## B313 native acceptance gate

1. Recover and recompile the exact pinned B307 transport source instead of reusing an opaque object with an incompatible structure.
2. Implement a *read-only*, native, SRAM-visible pending/ACK snapshot and confirm the original guarded join remains its sole completion authority.
3. Instrument CPU0 one/two-voice execution and CPU1 ACK with **actual JieLi TIMER** readings; measure representative worst cases with full drum/FX/bass/filter load. Calibrate a defensible voice WCET and join reserve (otherwise callback always returns zero).
4. Audit linked RAM, XIP, stack and protected flash; run matched 9-case dual-core emulator tests with injected faults/timeout/wraparound.
5. Only after all prior passes, prepare an isolated rollback-protected physical build for explicit owner approval. Preserve 6 FM synth voices, Bass, 16 drums and all filter characters.

No B312 source PASS can be interpreted as proof that FM857 crackling is fixed.
