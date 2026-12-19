# B311 — independently checked owner review evidence (19 December 2026)

**Archive:** `B311_BUDGETED_NONBLOCKING_OVERLAP_SOURCE_REVIEW_ONLY.zip`  
**SHA-256:** `b7fab917f4d6dc6947d6952c1ff664d314868e5599d02d430048ba6a4a993c57`  
**Result:** `PASS B311 57 HOST HANDOFF CASES + 16 SYNTHETIC BUDGET SCENARIOS - SOURCE ONLY`.

## What was independently verified

- Nine ZIP members; ZIP CRC and paths/uniqueness clean. No `.fwsc`, `.elf`, or `.bin` artifacts.
- The actual `b250_render.h`, `b311_budget.h` and `b311_host.c` files each match the SHA-256 recorded in `receipt.json`.
- Using independent inverse replacements (optional callback struct fields removed; conditional first/second voice substituted by B307's fixed two-voice loop; post-join loop bound restored), the B311 proposed render header reconstructs the exact original B307 pinned render header SHA-256 `fe407bb019b196659e04a11abb43c119a8d770c8f1649e97724cffe5af6718e4`. The transform therefore changes those three locations only; full native archive provenance remains the runner's assertion.
- Re-extracted the four C/header sources to a fresh isolated directory, independently compiled `b311_host.c` with `cc -std=c11 -O2 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all`. Host compile exit 0, execution exit 0: `PASS B311 57 host handoff cases, fail-closed budget, digest and fault routes`.
- The 57 cases cover seven policy states × eight handoff modes plus the null-link path. The output checks validate all seven local voice outputs in successful/QUIESCENT paths, and expected partial render on FATAL. Fatal/digest mismatch/failed retire paths preserve the original decision outcomes.
- Independently re-read all 16 synthetic timing scenarios: **six** allow an extra pre-join voice (voice costs 4k or 8k hypothetical ticks with CPU1 still pending); **ten** reject it. **Zero** of the allowed scenarios reaches the illustrative pre-join worker threshold late. All **eight** two-voice scenarios modelled as `retire_even_if_cpu1_finished_before_join` are rejected by the budget gate.
- B311 requires both 24,000 worker and 120,000 half guards strictly greater than estimated `WCET + join reserve`, with unsigned overflow denial; missing callback, unset WCET, observed-ready CPU1, invalid mailbox or callback error default to the one-voice path.

## Qualification: not a real-time timing PASS

This is **a source and host-mock validation** of the decision contract, not a JieLi native link, dual-core emulator run or hardware performance test. The C mock's CPU1 ACK and digest functions are stubs; successful output comparisons are mocked seven-voice FM functions, **not DSP rendering of real DX7 patches or an audible test**. Six approved synthetic scenarios do not mean six actual timing improvements. The 4k/8k/12k/16k voice costs and 1k join reserve are illustrative, not measured on the device.

The candidate does not implement a real, memory-order-correct CPU1 pending/ACK readiness probe, does not calibrate a second-voice upper bound, and does not account for real instrumentation/IRQ/join overhead. It must remain fail-closed and source-only. `b251_transport.c` and all hardware firmware images have been left unchanged.

## B312 native evidence gate

1. Implement a **read-only** JieLi target callback to return `1` only if CPU1 is still pending, the exact submitted job is valid, the mailbox has no fault/stale fields, and externally established worst-case second-voice cost plus join/callback/IRQ reserve fits strictly inside both original deadlines. Callback must not consume an ACK, alter shared data, change `inflight`, publish a digest, or initiate a worker retirement. Never extend either watchdog.
2. Profile exact native CPU0 first/second voice timing on representative low- and high-cost DX7 patches, with realistic sample/drum/Bass/filter bus load, before enabling the callback. Record **worst-case** as well as peak observations and leave WCET unset until a sound bound exists.
3. Re-link a review-only native candidate, audit flash/RAM/stack, exact B307 ancestry, seven voices, 16 drums, and all nine original render hook sites; run the two-core emulator with injected valid, invalid, timeout, wraparound, stale-ACK, digest-fault and quiet/retire paths.
4. After native/emulator parity, conduct an owner-approved isolated hardware timing trial with strict rollback, matched project, audible and deadline counters. Do not flash or release based on B311 host PASS.

**FM857 stays installed; no FWSC or hardware approval.**
