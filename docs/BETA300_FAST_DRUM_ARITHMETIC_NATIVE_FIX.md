# B300 — Fast, bit-exact drum arithmetic for FM856 successor

**18 December 2026 — native review only, not an installable firmware.**

## Why this is the right correction to test

FM856 physical hardware confirmed that live pad tapping over the same sequenced song produces crackling and missed audio-half deadlines in **both** CPU modes.

| Same song | Before live pads | After live pads |
|---|---:|---:|
| SINGLE CORE TOT | 5,440 µs | 5,978 µs |
| SINGLE CORE LATE | 0 | 145 |
| SINGLE CORE FLIP | 0 | 452 |
| DUAL CORE TOT | 5,291 µs | 5,683 µs |
| DUAL CORE LATE | 0 | 0 |
| DUAL CORE FLIP | 0 | 86 |

The absolute counter counts come from different tests and are not comparable event rates. At 44.1 kHz the nominal 256-frame duration is approximately 5,805 µs; the single-core peak exceeds it by about 173 µs. The failure is shared with the serial drum renderer; blindly redistributing FM work between cores would not fix the baseline.

## Exact B300 source change

The source transformer is scripts/beta300_fast_drum_arithmetic.py. It accepts the **exact hash-pinned B288 CPU0-FM / CPU1-drums native main** and edits only the original serial drum loop and detached CPU1 worker drum loop.

Each loop replaces four costly 64-bit arithmetic operations with bit-identical, bounded 32-bit operations:

1. G.711 µ-law interpolation, preserving the original negative-value arithmetic-shift floor with unsigned magnitude multiplication plus corrected rounding. Bound: 64,248 × 65,535 + 65,535 fits uint32.
2. Drum retrigger-envelope gain multiplication: signed Q15 product fits signed32.
3. Sample × velocity/pad gain: max absolute intermediate 32,124 × 65,792 = 2,113,502,208, within signed32.
4. DRUM mixer gain: max intermediate below 413 million, within signed32 for levels 0–100.

This does **not** change pitch, sample rate, gain, sound, number of voices, filter/FX order, memory layout, timing guard, CPU1 mailbox, code used to save, or flash sectors. It does not insert an unproven new buffer algorithm or relax the 1 ms CPU1 job timer.

## Existing host proof — completed

Independent reference and fast state machines compared every output sample and state in the exact B288 host drum fixture, compiled with strict warnings and undefined-behaviour sanitizer.

**PASS: 1,280,000 output samples; 20,000 randomized 64-frame cases; 2,858 forced CPU1 quiet fallback blocks; no state mismatch.**

This includes active/inactive pads, overlapping voices, fades, retriggers, random velocities, levels and mute. Source-only B300 main SHA-256: **87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98**. Numerical parity does not yet prove the JieLi compiler generates fewer cycles.

## Run the real native check on Mac

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b300-fast-drum-arithmetic-native

    python3 -m py_compile scripts/beta300_fast_drum_arithmetic.py scripts/beta300_drum_fast32_native_review.py
    python3 -m unittest discover -s tests -p 'test_beta300*.py' -q
    python3 scripts/beta300_drum_fast32_native_review.py

If B300 exists locally already, switch to it and pull with --ff-only. Do not delete the untracked B276 fixtures.

The runner finds the original accepted B288 ZIP by SHA-256 and replays the exact original and optimized drum paths under sanitizer. It then recompiles **only main_b300.c** with the installed JieLi PI32v2 toolchain and links it against the unchanged accepted B288 CPU1 transport, flash guard, entry assembly, FM and Bass objects. It verifies ELF, memory floor, worker stack and batch, code sections and required symbols. It writes an evidence ZIP:

**B300_FAST32_CPU0_CPU1_DRUM_NATIVE_REVIEW_ONLY.zip**

Upload that ZIP on PASS or STOP. Use --source-only to run host tests without the native toolchain. Never flash the generated ELF or source ZIP.

## Last stage toward a physical fix

On native PASS: rebase the **existing** automatic-core and resonant-filter overlays to the new code addresses, package a uniquely identified FM857 candidate, independently recheck the entire FWSC and protected bank/journal boundaries, and make the existing Web Companion support FM857 complete project save/restore. Validate emulator/host first; then ask the owner for explicit approval of one exact firmware SHA before installation.

Once a candidate is approved, compare identical manual pad taps and busy project on physical SINGLE/DUAL with TOT, LATE and FLIP. A physical speedup and reliable audio are **not yet claimed**. If the new native compiler output shows no meaningful improvement, change the algorithm rather than treating test parity as speed proof.

All 6 FM voices, Bass, 16 drum pads, A/B/C samples, reverse slices, filters, FX and project compatibility remain protected. No feature cuts or uncontrolled flash experiments.
