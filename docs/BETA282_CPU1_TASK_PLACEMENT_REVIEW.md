# B282 — CPU1 placement comparison: six-FM vs drum/sample worker

**Date:** 17 December 2026. **Status:** OFFLINE ARCHITECTURE REVIEW ONLY. **Branch:** feature/b282-core-placement-offline-review.

No firmware, flash, USB transfers, DSP implementation changes or native/emulator benchmark in this stage. These are source-guarded static memory estimates, not proof of sustained physical scheduling.

## Physical trigger and cautions

FM855 hardware with Overloaded project playing: owner reports a **physical drum-pad press** coinciding with DUAL CORE changing to **SINGLE WORK**, severe clipping/crackling. Screenshot: CTL36, OPS2011, MIX4412, TOT6461 microseconds, LATE232, FLIP274. Nominal 256-frame half-buffer at 44.1kHz is approximately 5805 microseconds, so the displayed TOT exceeds it by ~656 microseconds. Values are peak observations, not additive phase traces. LATE/FLIP are observations since the last reset, not rates.

SINGLE WORK does not by itself prove timeout; B265 shows it can indicate worker failed/attempted or an unclassified retirement. A drum trigger is a reproducible correlation, not a confirmed cause. Retain FM854 exact rollback SHA-256 6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf and verified complete project backup. Stop overload testing while unstable.

## Architectural constraints

CPU0 remains responsible for physical audio/DMA, final mix, IRQs and controlled flash ownership in both proposals. CPU1 does independent rendering and returns data before dependent effects and final output. Do not reassign whole audio hardware ownership to CPU1 as part of this experiment.

Existing job sizes: 64-frame CPU1 blocks, four per 256-frame half. B251 timer cutoff is provisional 24000 ticks/job (~1ms) and 120000 ticks/half (~5ms). Never relax these limits without instrumented proof.

Source and linked audit: current three-FM-voice batch 2696 B, native voice state 472 B, 64-frame int32 output 256 B, drum shadow 580 B, linked static free 3428 B, mandatory free reserve 3072 B. B276/B277 preserved B275 RAM layout, but neither proposal below has been compiled or linked.

## Results

| Metric | A: all six FM voices on CPU1 | B: drums plus A/B/C on CPU1 |
|---|---|---|
| CPU0 | Bass, drums, samples, FX, final mix | All FM voices, Bass, final FX/mix |
| CPU1 | Six FM voices | Drum voices and three sampler lanes |
| Current comparable success | Three remote FM voices worked on FM850 | Four- and sixteen-drum CPU1 emulator parity; FM855 pad-trigger regression |
| Proposed transferred output | Six FM voice outputs | Four distinct 64-frame raw audio buses |
| Static free (initial estimate) | **1824 B** | **5100 B**, before new sampler state |
| Reserve margin | **-1248 B, FAIL** | **+2028 B, conditional only** |
| Key risk | Six-voice job deadline and extra batch RAM | Pad-edge/worker retirement, sample retrigger, raw NOR/XIP and FX ordering |

**A formula:** 3428 existing free + 580 removable drum shadow - 3 additional remote voices × (472 state + 256 output) = 1824 free. This rejects *straight doubling of the existing buffer*, not every possible six-FM design. Buffer sharing/streaming would need an independent native design and linked proof.

**B formula:** 3428 existing free + 2696 removable three-FM batch - 4 × 256 new output buses (drums/A/B/C) = 5100 free, with 2028 B to cover missing sampler state, control snapshots and other allocations before crossing reserve. Drum shadow is assumed retained. It is NOT a proven full memory fit. Crossfade samples, track-specific effects, stereo buses, worker stack and hidden dynamic state might require more.

**B0 milestone (drums only):** replacing the old FM batch with one 256 B raw drum bus gives 3428 + 2696 - 256 = **5868 free** with 2796 B above reserve, before new overhead. This would help isolate whether drum triggering itself breaks the worker. Does not solve the observed fault by itself.

## Critical-path issue

For either layout the simplest parallel render latency model is:

    prepare + max(CPU0 independent work, CPU1 work + transfer) + dependent mix/FX + scheduling overhead

Both layouts can be fast or slow depending on *the measured critical path*. The previous FM850 hardware snapshot reported single TOT5615 vs dual TOT4717 microseconds on a particular workload; that supports value from three-voice FM offload, but not the performance of six FM voices or rhythm-only CPU1. Do not use FM855's OPS/MIX peaks as directly transferable independent budgets or add peak phases as if simultaneous.

## Gate order

1. Instrument first-pad-edge CPU1 retirement: reason, last seq/ACK, bad/digest and timer, and whether flash or audio guards fired. Do not weaken timeout, hold or recovery logic.
2. Validate source-equivalent serial and remote rendering across physical pad onset/release/retrigger while a sequencer is running; preserve all 16 pad states and sample crossfades.
3. Produce *two separate review-only* native implementations, check memory floors, stack/IRQ/XIP constraints, correct ordered audio/FX, safe fallback and the full linked ELF. No new FWSC yet.
4. Benchmark both with identical Overloaded project, six FM voices, Bass, 4/16 drum patterns, three sampler tracks, filters and delay; measure worker peak, CPU0 wait, total half, LATE/FLIP and audible quality.
5. If evidence warrants, propose a new hash-pinned owner-approved image. Earlier approval covered only the exact FM855 B277 image.

## Provisional engineering call

**B is preferable on current *naive static-RAM sizing*; neither is a physical performance winner.** The next technical experiment should be B0 (drums only) plus the FM855 pad-retirement diagnostic, then optimized A vs full B. Do not move A/B/C onto CPU1 until raw flash interaction and sample retrigger/FX correctness are proven.

## Commands — read-only

From a clean checkout on the B282 branch:

    python3 scripts/beta282_dual_core_architecture_compare.py
    python3 scripts/beta282_dual_core_architecture_compare.py --json
    python3 -m unittest discover -s tests -p 'test_beta282*.py' -q

Expected first line: PASS B282 OFFLINE SOURCE/MEMORY COMPARISON - REVIEW ONLY.

References: BETA275_DETACHED_DRUM_NATIVE_AUDIT.md, BETA276_FM854_DUAL_CORE_DRUM_REBASE_REVIEW.md, BETA278_FM855_CORE_DRUM_EMULATOR_REVIEW.md, BETA281_FM855_OWNER_TRIAL_COMPANION.md, AUDIO_BENCHMARK_PROTOCOL.md.
