# B283 — CPU1 pad-trigger retirement diagnostic (SOURCE REVIEW ONLY)

**Parent:** B282 memory review. **Status:** no FWSC, no flash, no device access, no DSP change installed.

## Actual hardware evidence

Owner reports FM855 went from DUAL CORE to SINGLE / WORK when a physical drum pad was pressed during the playing Overloaded project, accompanied by severe crackling. Photo records CTL36, OPS2011, MIX4412, TOT6461 microseconds, LATE232 and FLIP274. The nominal 256-frame half-buffer at 44.1kHz is approximately 5805 microseconds. These are peak observations, not measured per-core timing or proof of one cause.

## Source-derived possible reasons

B251 join may retire CPU1 because its 24000-tick job or 120000-tick half cutoff was reached, because its bounded polling exhausted, because CPU1 reported M.bad, or because ACK/completion/returned result failed. Submit may fail for stale sequence/ACK. The B250 render adapter also retires upon a digest mismatch. B251 quiet has strict cooperative retirement, hold confirmation and stack-canary requirements. B265 can show WORK for a failed transport or retirement without a classified reason. A pad-trigger correlation is not equivalent to a confirmed deadline timeout.

## What this proposal generates

Run the B283 Python source generator against the repository original B251 transport, B250 render header and B265 auto-core policy. It produces a ZIP containing **proposed** amended C source files and a receipt with input/output hashes. Original tracked sources are not modified and firmware is not generated. One currently unused CPU0-owned mailbox word, pad0[6], is proposed for a first-failure diagnostic code. Existing bottom-strip text would display the latched reason:

| Proposed display | Observed condition |
|---|---|
| WORK/JOB | Job timeout threshold observed at fallback |
| WORK/HALF | Half-buffer timeout threshold observed |
| WORK/CPU1 | Worker set bad mailbox status |
| WORK/ACK | ACK arrived but completion/result validation failed |
| WORK/POLL | Bounded poll ended, other reasons not observed |
| WORK/DIGEST | Worker output digest mismatched |
| WORK/SEQ | Submission sequence/ACK precondition failed |
| WORK/SUB | Submission on failed/in-flight state |
| WORK/HOLD | Cooperative retirement / hardware hold failed |
| WORK/STACK | Worker stack canary invalid |
| WORK/FLASH | Flash-guard entry retired CPU1 but strict clean-restart checks failed |

This is a *diagnostic proposal*, not hardware verification. It records first observed failure only, not exact elapsed cycles or root cause. A fatal fault might not display text. Instrumentation overhead may affect deadlines.

## Non-negotiable implementation gates

- The diagnostic source inputs are pre-B275 base files. Integrate the change **after** the B275 drum-source transform and rebase B265/B271 FM855 overlays against the correct linked symbols. The review ZIP is **not** a drop-in firmware patch.
- Do not weaken or extend worker job/half cutoffs, output digests, flash guards, cooperative retirement, hold or stack checks.
- No new static state is intended, but an authentic JieLi native link must verify SRAM/BSS, stack high-water, XIP/hook and app-bank bounds. Do not treat this textual source transformation as native proof.
- Preserve exact FM854 rollback and separate verified complete-project backups.
- Subsequent physical firmware testing needs explicit fresh approval of a newly SHA-pinned image. The FM855 approval does not authorize this proposal.

## Read-only Mac commands

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b283-pad-retirement-diagnostic-review
    python3 -m unittest discover -s tests -p 'test_beta283*.py' -q
    python3 scripts/beta283_pad_retirement_diagnostic_review.py

If the local branch already exists, use git switch with the existing branch name instead of --track. Stop on unexpected local changes. Expected output:

    PASS B283 CPU1 RETIREMENT SOURCE PROPOSAL - REVIEW ONLY / NO FWSC

Upload the ZIP path printed after UPLOAD. The next substantive step is native integration and review, then an owner-approved controlled hardware trial if justified. After isolating the pad cause, resume B282 CPU1 six-FM vs drum/sample comparison; neither architecture is currently a measured winner.

Reference: BETA282_CPU1_TASK_PLACEMENT_REVIEW.md and BETA281_FM855_OWNER_TRIAL_COMPANION.md.

## R1: guard-path distinction following independent ZIP review

The first B283 archive (ZIP SHA-256 6776103cbf41b5fc247e5d83d9caadb6ca765b765a0de1f4fdc1d9d09127c686) passes CRC and all three proposed source hashes. A further linked-source inspection found that the B254 FL_FAR raw-NOR wrappers call b254_flash_guard, whose b251_quiet call is replaced by b265_flash_quiet at the exact rebase hook 0x0201f112. The old B265 label can say SINGLE / WORK when retirement succeeds but retired_clean rejects the resulting incomplete sequence or acknowledgement. That occurrence would not necessarily latch an existing B283 error code. The R1 source generator records WORK/FLASH in spare pad0[6] when that guard path is unclean, without changing the safety verdict, and the footer displays it as the first cause unless a deeper fault was latched earlier.

This is a **hypothesis and diagnostic**, not proof that physical pad presses actually call a raw NOR function. Direct XIP sample reads, flash service details and real CPU1 timing still require a native source/control-flow audit. Do not bypass the raw-flash/XIP guard or treat WORK/FLASH as a recoverable condition.

Run current B283 branch tests and generator again after updating. R1 changes proposed C source only; no FWSC, no hardware permission and no native linker result. Keep the B283 first uploaded ZIP as historical R0 evidence. Native gate next.
