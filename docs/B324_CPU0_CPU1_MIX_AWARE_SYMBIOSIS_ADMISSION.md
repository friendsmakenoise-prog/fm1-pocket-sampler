# B324 — CPU0/CPU1 cooperative scheduling: MIX-aware admission preflight

**Date:** 26 December 2026  
**Branch:** `feature/b324-cpu-symbiosis-mix-aware-admission-review`  
**Disposition:** PASS *historical native emulator trace correlation* and *host-only conservative budget simulation*. **NO PI32v2 firmware change, NO timer calibration, NO adaptive second voice enabled, NO FWSC, NO device writes.**

## What changed in our understanding

The FM857 busy-project hardware snapshots showed:

| | Sample C playing | Sample C muted |
| --- | ---: | ---: |
| TOT (observed peak µs) | 6,203 | 5,798 |
| MIX (same peak-buffer component, µs) | 3,312 | 2,951 |
| LATE (accumulated) | 566 | 0 |

The owner confirms that reducing Sample C's volume does **not** change the audible crackling. The original audio buffer has 256 frames at 44,100 Hz, giving **5,804 µs per half-buffer** (integer floor). The active C peak exceeds that duration by **399 µs**, and the muted peak has only 6 µs margin. The `LATE` values cannot be treated as event rates without equal reset points/durations; the peak values also are not average CPU load.

Native source confirmed that muting Sample C happens after rendering the slice; the state advances even if the channel's bus contribution is later zeroed. Removing muted voice calculations or disabling filters would compromise functionality.

## Independent retrospective CPU1 join/ACK trace audit

B324 correlates two **exact independently accepted owner emulator archives**:

- `B309_CPU0_JOIN_CPU1_SUCCESS_EMULATOR_REVIEW_ONLY.zip`: 48,882 bytes, SHA-256 `8a9b708b648a2bd18c222dca0889a867bb7c4212fb24bc271c85d4be6cf73bc6`.
- `B310_CPU1_ACK_CPU0_GUARDED_JOIN_EMULATOR_REVIEW_ONLY.zip`: 108,638 bytes, SHA-256 `57a14085d680963d0b0509757d478ed6975a06e7710ed6e898c5d78e923ad52e`.

Both originally passed their 18-case emulator gates; both expressly disclaim hardware timing calibration. The B324 script verifies both exact archive SHA-256s and ZIP CRCs, authenticates the reference receipts, and joins every B309 job to the corresponding B310 job on **case, version, job number, snapshot, CPU0 join entry, CPU1 compute start, CPU1 worker start**. It additionally checks CPU1's compute-success precedes the ACK store and join-before-ACK assertions match signed differences.

**34/34 paired job timelines pass.** Five CPU1 workloads × two versions, 17 jobs/version:

| Schedule | Total jobs | CPU0 join before CPU1 ACK | CPU1 ACK reached by join |
| --- | ---: | ---: | ---: |
| B301, one prejoin CPU0 voice | 17 | **17** | 0 |
| B307, two prejoin CPU0 voices | 17 | **8** | **9** |

Under the B307 two-voice schedule, both 16-drum workloads (eight jobs) still reach CPU0 join **before** CPU1 ACK. Both four-drum workloads (eight jobs), plus one digest-fault scenario, have CPU1 ACK before CPU0 join. Thus we can observe efficient overlap for light CPU1 workloads but remaining join wait under heavier CPU1 drum workloads.

**These are global emulator instruction-step orderings, NOT PI32v2 TIMER ticks, wall-clock microseconds, CPU1 WCET or physical hardware deadlines.** We cannot use these gaps to enable more CPU0 work or claim crackle is fixed. B310 itself explicitly reports `ack_memory_visibility_proven=false` and `hardware_deadline_safe_proven=false`.

## Conservative future scheduling model

B312's original source-only `b312_probe_can_add_voice` already denies adding a second CPU0 voice unless a real worker is pending and the additional voice plus join fit within the provisional **24,000 job / 120,000 half-buffer TIMER tick** limits. B313's actual target `b312_probe_pending` sets extra-voice WCET **zero**, leaving the adaptive voice **disabled** and the original 20-byte CPU1 transport structure unchanged.

**B324 adds a missing future-work reserve**: even if the CPU1 job and next CPU0 voice fit into the near-term join deadline, CPU0 still has other synth voices, chopped Sample A/B/C playback, resonant filtering, FX and DMA submission **after** the join. Sample C can substantially enlarge that post-join work. The B324 *pure, unlinked C model* therefore admits a further CPU0 voice only when all of the following hold:

1. CPU1 is enabled, inflight, healthy and the sequence/sequence-inverse/ACK snapshot agrees (same fail-closed categories as B312).
2. **Hardware calibration is explicitly valid**; all five measured bounds are nonzero: next CPU0 voice WCET, CPU1 remaining WCET, join/retirement WCET, **post-join CPU0 audio WCET including active A/B/C plus all FX**, and an extra memory-contention/IRQ safety reserve. Any unknown = DENY.
3. The parallel work window is the **maximum** of next CPU0 voice and CPU1 remaining drum work (not their sum), followed by the join reserve. Strictly less than the available job budget.
4. That parallel window **plus post-join audio WCET and safety reserve** is strictly less than the remaining half-buffer budget.
5. All sums are `uint64_t` to fail closed on over-large `uint32` measurements; `uint32` TIMER differences support ordinary 32-bit wrap only when the elapsed time is smaller than a full timer cycle.

**Caution:** B313's 24k/120k TIMER bounds were explicitly *provisional*, NOT calibrated to a hardware clock. The B324 source cannot be attached to firmware until those limits, timer resolution, CPU0 and CPU1 WCETs, memory visibility, and post-join active Sample C costs are measured or bounded conservatively. It is not an invitation to set `calibration_valid=1` without evidence.

## Host proof and review archive

Independently compiled the original B324 C admission test under **GCC and Clang, both `-O0` and `-O2`** with `-Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all`. All four builds pass **300,000 randomized admission cases** plus extensive zero/unknown/snapshot/fault, strict boundary, over-sized input and TIMER-wrap checks. Under the synthetic case generator, exactly 253 of 300,000 tested snapshots passed *when calibration was deliberately marked valid*; all cases with missing calibration were denied. This number describes synthetic inputs only and has no connection to real hardware performance.

Independent analysis-workspace ZIP `B324_CPU0_CPU1_MIX_AWARE_SYMBIOSIS_READ_ONLY.zip`, SHA-256 **`a3e690031e50660eb9d1d34fbae0443bb99c759008edc507e8906f8185b2dfc5`**, contains the 34-job correlation receipt, an independently host-tested original C policy and a C test harness. It contains **no firmware**, no user's sound files and no firmware flashing capability. The GitHub branch contains corresponding review-only reimplementations and a macOS/Linux source-C CI gate.

## Exact next evidence needed

1. Continue the independently preflighted **B323** actual owner Mac native matrix, **if already running**, and upload its review ZIP. Its source CI passed Mac/Linux; full PI32v2 code size and nine-case emulator are not yet observed. We do not need a separate B324 Mac run.
2. Determine which of the four B323 volume gain variants (if any) actually shrinks the native PI32v2 mix function, preserving the nine musical digest cases.
3. For the CPU symbiosis hardware phase, obtain **CPU1 drum WCET, CPU0 per-voice WCET, post-join audio MIX/FX WCET with C active, join/retirement overhead, IRQ safety margin and TIMER calibration** from a separately approved diagnostic procedure. B317 FM858 `C0HX` raw peak reveals one CPU0 TIMER value only, not all of these quantities.
4. Develop an isolated target-native all-cost observer and repeat the **nine-case** parallel emulator, plus real-Sample-C-active traces, **before** considering adaptive overlap. Preserve the exact 64-byte mailbox, 3,072-byte CPU1 stack, 20-byte link, accepted nine original CALL sites, existing 5,856B free static RAM baseline and recovery invariants.
5. Only separately approve flashing a hashed, independently audited firmware candidate after FM857 rollback/project/sound and physical NOR safeguards. The verified two Complete Project backups and no-FWSC recovery kit remain the owner's recovery references.

**Bottom line:** the dual-core objective is active. B324 makes the scheduling decision aware of Sample C's expensive *remaining* audio processing rather than blindly spending every available CPU1 overlap slot. The model is safely unconnected to firmware until actual physical timing evidence exists.
