# FM855 hardware observations after B285 — 17 December 2026

**Status:** owner-reported physical observations, not a native timing measurement or verified root cause. **Installed firmware reported:** FM855 B281 approved image. Do not conflate with B286 emulator results, which remain pending. No firmware change or device write was performed by this documentation.

## Evidence update

1. The owner opened a **new project** and was able to press the physical drum pads without seeing the processor state change. No problems reported so far.
2. Earlier, while the **Overloaded project was playing**, a physical drum pad press coincided with transition from DUAL CORE to SINGLE / WORK and severe audio clipping. Screenshot previously reported CTL36 OPS2011 MIX4412 TOT6461 microseconds LATE232 FLIP274.
3. During use of the **new project**, owner performed an **onboard SAVE**. The FM-1 froze afterwards and reset. This happened without a Companion project-file transfer, so the reported reboot cannot be attributed solely to Companion restoration. Exact SAVE indication, playback-on/off state, persistence after reboot, and any flash guard/worker status were not captured.

## Interpretations and constraints

- Distinguish a **pad-triggered worker issue** from a **load-dependent worker retirement**. A successful physical pad trigger in the new project strongly weakens the hypothesis that all pad presses inherently disable CPU1, but does not exclude a particular trigger-state race or high-load failure.
- The currently integrated B251 worker has a provisional 1ms per-job and 5ms per-half cutoff; DUAL->SINGLE / WORK is an aggregate classification, not a proven CPU1 DSP timeout. Only instrumented first-failure reason and actual timing can discriminate timeout vs digest/ACK/flash guard.
- Onboard SAVE is a distinct repro involving the snapshot/journal/flash path. B254 raw-NOR wrappers retire CPU1, and B265 provides flash_quiet vs audio_quiet lifecycle. The owner SAVE freeze/reset may involve that interlock, a writer/journal failure, audio restart or a watchdog; no one cause is established.
- Record onboard-save/reset independently of the historical post-export PLAY reset; do not assume they are the same bug.
- If a SAVE appeared successful before the reboot, do **not** infer durable persistence or sound-bank integrity. Verify with existing backup comparison later, without overwriting the only known good archive.
- No extra physical stress tests, repeated SAVE attempts, or change in approved firmware are authorized by this report.

## Revised B286/B287 diagnostic priorities

1. Continue the **B286 review-only emulator** source/workload/fault-gate and acceptance review; it does not reproduce native hardware timing or real pad scanner.
2. Keep workload-dependent CPU1 failure hypotheses open: compare new/light project vs Overloaded at the same firmware and filters/FX, count audio LATE/FLIP and first WORK code without repeatedly driving a broken state.
3. Audit the exact **onboard SAVE** sequence separately: snapshot creation; flash guard and b251_quiet; pause/hold acknowledgement; journal write/readback; audio service restart; watchdog/reset path. Preserve nonvolatile data. Focus on the sequence near SAVE completion and after SAVE, not Companion transfer.
4. Any diagnostic FWSC or replacement processor layout requires a new exact-hash review and explicit owner approval. Do not simply raise worker deadlines or bypass flash safety checks.

## Acceptance consequences

- The prior claim 'physical pad press directly stops core1' should be downgraded to **'under the Overloaded project a pad press coincides with CPU1 retirement; not reproduced in new/light project'**.
- The onboard SAVE freeze/reset is **an independent user-visible stability blocker** for release, even if the DSP critical path improves.
- CPU0 synth / CPU1 drums/sample design remains a promising *RAM candidate*, not a performance-proven solution.

References: BETA282_CPU1_TASK_PLACEMENT_REVIEW.md, BETA283_CPU1_PAD_RETIREMENT_DIAGNOSTIC_REVIEW.md, BETA281_FM855_OWNER_TRIAL_COMPANION.md, BETA286_FM855_PAD_RETIREMENT_EMULATOR_GATE.md.
