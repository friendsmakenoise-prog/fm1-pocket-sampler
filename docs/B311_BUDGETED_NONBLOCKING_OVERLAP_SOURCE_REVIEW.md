# B311 — fail-closed, budgeted two-core overlap: source-only trial

**Branch:** `feature/b311-budgeted-nonblocking-overlap-source`  
**Ancestor:** verified B310 18/18 CPU0 join / CPU1 ACK-instruction emulator evidence  
**Exact source input:** SHA-pinned `B307_CPU0_TWO_VOICE_OVERLAP_NATIVE_REVIEW_ONLY.zip`  
**Safety status:** no FWSC, no hardware approval, no actual CPU1 readiness probe or calibrated second-voice WCET.

## Motivation

B310 showed that the fixed two-voice candidate (B307) makes CPU0 reach join *after* CPU1's ACK-store breakpoint for the four-drum traces, but still *before* it for sixteen drums. It also confirmed the original 24,000 TIMER-tick worker deadline and 120,000-tick half deadline are examined by `join` **before accepting ACK**.

Unconditionally performing a second FM voice can create a deadline failure, even when CPU1 finished. Equally, rejecting every second voice loses potential overlap in heavy-drum workloads. B311 explores the **decision contract**, not a physical target implementation.

## Exact B307 source-only transformation

`scripts/beta311_budgeted_nonblocking_overlap_review.py` validates the exact B307 native archive and seven-voice `b250_render.h`. It makes precisely three local edits to a temporary review-only header:

1. Extend the test `b250_link` with **optional** `b311_allow_extra(ctx,wcet)` and `b311_second_voice_wcet_ticks` members. Neither is present in production, and no runtime transport is modified.
2. After the first CPU0 voice, call the read-only decision callback **only** if a CPU1 job was submitted and a nonzero worst-case second-voice bound is supplied. Render voice 1 before the join **only** if the callback returns exactly `1`.
3. Complete remaining local voices after the original `join` with the same digest, retire, QUIESCENT, FATAL and fallback semantics. No DSP code, worker snapshot, timer limit, effect, drum path or project code changes.

**Fail-closed default:** absent callback, zero/unknown bound, CPU1 already ready, faulted/stale mailbox, insufficient worker/half budget, or callback error => **one voice** before the original join. An uncalibrated device must never enable two voices merely because the synthetic model says it can.

## Review-only budget gate

`hardware/ac791n/review/b311/b311_budget.h` has a small pure-C decision function. It requires:

- CPU1 still pending (a sampled indication, not authenticated acceptance);
- no observed invalid mailbox/fault condition;
- nonzero **calibrated** worst-case additional voice cost and nonzero join-reserve;
- current job and half elapsed counters strictly below original guards;
- `voice_wcet + join_reserve` strictly **less** than *both* remaining time budgets, with overflow protection.

A future native callback must use wrap-safe `uint32_t` timer subtraction, a memory-order-correct CPU1 ACK/fault read and measured upper bounds including callback, IRQ, join entry and relevant hardware jitter. It must never read/write CPU1 output buffers, accept a digest, clear `inflight`, or bypass `join`/retirement. It must never emit `1` without a defensible hardware upper bound.

## Tested and not tested

**Host-only C mock:** 7 policies × 8 submit/join/fault modes = **56**, plus one NULL-link fallback => **57 handoff cases**. Validates expected seven local voices, output bytes, optional call count, no-job, success, QUIESCENT, digest mismatch, failed retirement, invalid join return, submit/worker fatal, serial fallback. Includes strict worker and half boundary/overflow checks. This fixture was locally compiled and ran PASS against the transformed B307 header.

**Python synthetic sweep:** 16 combinations of assumed per-voice and CPU1 costs, a deliberately hypothetical 1,000-tick reserve. The gate must never approve a second voice in any model scenario where it forces an original worker-deadline violation. This is illustrative only; the costs and reserve have **not** been measured on a physical FM-1.

**Not yet done:** native JieLi recompile / linked RAM & flash budget / nine-case emulator, actual second-voice worst-case timing, physical ACK visibility, deadline miss counts and audible performance. Source-level PASS **does not** permit flashing.

## Mac owner review

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b311-budgeted-nonblocking-overlap-source 2>/dev/null || \
git switch --track origin/feature/b311-budgeted-nonblocking-overlap-source
git pull --ff-only origin feature/b311-budgeted-nonblocking-overlap-source
python3 -m py_compile scripts/beta311_budgeted_nonblocking_overlap_review.py &&
python3 -m unittest discover -s tests -p 'test_beta311*.py' -q &&
python3 scripts/beta311_budgeted_nonblocking_overlap_review.py
```

Expected upload: `B311_BUDGETED_NONBLOCKING_OVERLAP_SOURCE_REVIEW_ONLY.zip`. Upload it even if STOP. If the pinned B307 ZIP moved, supply `--b307-zip /absolute/path/to/B307_CPU0_TWO_VOICE_OVERLAP_NATIVE_REVIEW_ONLY.zip`.

**Leave FM857 on the hardware.** The next gate is integrating an instrumented *review-only native* callback with measured worst-case bound and the preserved 24k/120k deadlines before any public or owner hardware candidate.
