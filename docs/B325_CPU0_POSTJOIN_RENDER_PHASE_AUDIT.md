# B325 — read-only CPU0 post-join audio phase audit

**Date:** 26 December 2026  
**Status:** PASS — exact archived B313 native-source control-flow audit, confirmed with B324 independently accepted CPU1 emulator timeline evidence. **NOT** a direct readback of installed FM857; **NO firmware, no real TIMER calibration, no flash approval, no device writes.**

## Why B325 exists

The owner's FM857 busy-project comparison was:

| Peak-buffer measure | Sample C playing | Sample C muted | Difference |
| --- | ---: | ---: | ---: |
| CTL | 40 µs | 39 µs | +1 µs |
| OPS | 2,846 µs | 2,806 µs | +40 µs |
| MIX | 3,312 µs | 2,951 µs | **+361 µs** |
| TOT | **6,203 µs** | **5,798 µs** | **+405 µs** |
| LATE (accumulated) | 566 | 0 | Not directly comparable as event rates |

The nominal audio period is 256 frames × (1,000,000/44,100) = **5,804.988... µs**, with the firmware's integer constant `BB_AUDIO_HALF_US=5804`. Thus the playing peak is **399 µs above** that rounded budget, while the muted peak has only **6 µs margin** against the firmware's integer threshold. The owner's additional controlled observation is that **reducing Sample C volume does not change the audible glitching**.

The MIX increase accounts for **361/405 = 89.1%** of the observed difference in TOT. This alone is *not* proof Sample C rendering is the only excess work or that the machine's running FM857 binary has exactly the same instructions as the B313 review source.

## Exactly audited source and control-flow

Authenticated `B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip` SHA-256
`80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32`, with original `main_b300.c` SHA-256 `87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98`. Verified that B313 had 9 passed native two-core emulator cases, `flash_approved=false`.

This is the exact order in `bb_fm_render()` and `bb_audio_service()`:

1. **Four 64-frame blocks per audio half.** `BB_HALF_FRAMES=256`, `BB_MSFA_N=64`, nominal 44,100 samples/s.
2. At each block, `bb212_work[0]` (**CTL**) times voice sync, LFO and filter/crush/delay preparation.
3. Next, `bb212_work[1]` (**OPS**) times the complete FM voice render stage. If the original native dual-core transport is active, `b275_snapshot()` then `b250_render()` submit detached drums to CPU1 and **join/retire CPU1 before OPS ends**. Thus a CPU1 join wait contributes to OPS, not MIX. In the source-only B313 readiness probe, `next_voice_wcet_ticks=0` and `join_reserve_ticks=0`, so **additional adaptive prejoin FM voices remain disabled**.
4. `bb212_work[2]` (**MIX**) times the *remaining per-frame* synth gain, drum/sample mixing, `bb_sample_mix_one`, **`bb_chop_mix_one` for A/B/C**, independent per-track `bb76_insert_bus`, compressor when active, click and preview, delay, master gain and clipping.
5. `bb_audio_service` totals the full half-buffer render, increments cumulative `LATE` on `us > 5804`, and on a new TOT peak saves **CTL/OPS/MIX from the same peak half-buffer**. `FLIP` separately records a change in the DMA free-half indicator during rendering. These are **not per-second rates**.

The B313 transport shows CPU1's detached `b275_worker` drums, authenticated output digest, and CPU1 `ACK` publication. The existing 24,000 job / 120,000 half TIMER tick watchdog values are **provisional and not calibrated** to physical clock time.

The previously authenticated B324 owner archive
`B324_CPU0_CPU1_MIX_AWARE_SYMBIOSIS_READ_ONLY.zip`, SHA-256
`a3e690031e50660eb9d1d34fbae0443bb99c759008edc507e8906f8185b2dfc5`,
confirms 34 independently paired emulator job timelines: original B301 17/17 CPU0 joins before CPU1 ACK; B307 8/17 before ACK; heavy 16-drum examples still wait. These are **global simulator instruction steps, not hardware TIMER cycles**. The independently generated archive's receipt uses `results.{b301,b307}.joins_before_ack` (not the separate GitHub audit script's `counts` naming), and it flags `hardware_cpu1_wcet_calibrated=false`.

## What this means for the symbiosis plan

The CPU1 coordination can save time in **OPS**, but if a heavy project spends **3,312 µs in MIX after the join**, freeing some OPS time may not cure the underlying post-join pressure. Future admission must reserve the full post-join A/B/C+FX+DMA cost, as the **B324 fail-closed scheduling model** requires.

Next useful physical measurements, only in an independently approved diagnostic firmware:

- CPU0-observed job submission → CPU1 ACK delay and CPU0 join-wait, on a fixed timer domain.
- Peak OPS per 64-frame block, separated from the measured join-wait.
- Peak post-join MIX per block with Sample C playing and muted, ideally with deterministic active-voice load.
- Raw TIMER calibration relative to audio frames, and matched 15–30s playback windows with reset LATE/FLIP counters.
- Full ABI/XIP/memory protection and nine-case audio emulator parity. **Do not add mailbox fields or enable adaptive second voices until hardware WCET and safe margins are established.**

## Evidence / reproducibility

Read-only audit archive `B325_CPU0_POSTJOIN_RENDER_PHASE_AUDIT_REVIEW_ONLY.zip`:

- **8,987 bytes**, SHA-256 `7c349732ba0a8c58c54f08c4b5db101dac11d7b81a54784100ad6348700b188c`.
- Five CRC-clean entries: `receipt.json`, `B325_CPU0_CPU1_RENDER_PHASE_MAP.md`, `README_REVIEW_ONLY.txt`, complete standalone `beta325_cpu0_postjoin_phase_audit.py`, and `test_beta325_readonly.py`.
- Tests: **4/4 PASS** against actual owner B313 and B324 ZIPs, including a source mutation, a CPU0 voice-overlap/order mutation, owner counter decomposition and no-FWSC checks.
- No firmware, native binary or owner sound data in the evidence archive.

A condensed repository source gate is in `scripts/beta325_render_phase_source_gate.py`. The full independently executed read-only audit script and tests are retained in the owner-download B325 evidence ZIP.

**Owner action now: none.** B323 native gain-variant matrix is a separate existing Mac build/test dependency; do not rerun B321 or install B317 FM858 for B325.
