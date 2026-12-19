# B309 — CPU0 join versus CPU1 compute-success emulator review

**Branch:** `feature/b309-join-timing-emulator`  
**Baseline:** B301 one-voice FM857 native-review application  
**Candidate:** B307 two-voice native-review application  
**Policy:** source/emulator evidence only; no FWSC and no physical device operations.

## Why B309 exists

B308 independently passed nine serial/parallel, 4/16-drum, retrigger and digest-fault cases for each application, with matching audio and state hashes. Its snapshot-to-snapshot global emulator step intervals did not establish actual CPU waiting or device deadlines.

B309 reuses the exact B308 SHA-pinned application fixtures, unchanged B286 nine-case emulator engine and preserved native audio code. It adds two *breakpoints*, not firmware instructions: native CPU0 `join` entry, and CPU1's success-return instruction inside `b251_compute`, after `b275_worker` and output digest. Both are resolved from each build's own symbol table and disassembly; no B301 program counters are reused for B307.

Eight breakpoint addresses in total capture the original audio, snapshot, worker, digest-fault and fatal-path points plus the two new markers. Missing events, insufficient or excess jobs, incorrect event ordering, a mismatched output/state hash or a failed emulator case STOP the review.

## What gets measured

For 4 and 16 drum workloads, including retriggers, and the digest-fault path, pair each observed CPU0 snapshot with the same ordinal CPU1 worker and CPU0 join. Record global emulator step-counter spans:

- CPU0 snapshot to join;
- CPU1 compute start to compute-success;
- CPU0 join minus CPU1 compute-success (negative: join before success; positive: compute-success before join).

**Important:** CPU1 compute-success occurs *before* SRAM ACK publication and CPU0 digest acceptance. A positive difference does not prove an ACK was ready. The emulator's global step counter is not calibrated to hardware TIMER ticks, CPU cycle totals, milliseconds or real-time audio-buffer deadlines.

The existing B251 worker guard still tests elapsed time **before** observing the ACK. A late join can therefore miss a completed worker and cause a safe fallback. B309 does not relax the 24,000-tick worker guard or the 120,000-tick half guard.

## Acceptance and next gate

B309 can pass as a trace-integrity and functional-parity test even if the candidate has **worse** join timing; the measured data, rather than the PASS label, determine whether two-voice overlap is a sensible next hardware candidate.

Before flashing anything, perform a separate target-clock or independently calibrated timing study of worst-case end-to-end audio-half completion and watchdog/fallback frequency under realistic six FM voices + Bass + 16 drums + filters. Preserve original safety/fault/recovery paths and a backed-up FM857 rollback.

## Owner run

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b309-join-timing-emulator 2>/dev/null || \
git switch --track origin/feature/b309-join-timing-emulator
git status --short
git pull --ff-only origin feature/b309-join-timing-emulator
python3 -m py_compile scripts/beta309_join_timing_emulator_review.py &&
python3 -m unittest discover -s tests -p 'test_beta309*.py' -q &&
python3 scripts/beta309_join_timing_emulator_review.py
```

Upload `B309_CPU0_JOIN_CPU1_SUCCESS_EMULATOR_REVIEW_ONLY.zip` **even if STOP**. FM857 remains installed.
