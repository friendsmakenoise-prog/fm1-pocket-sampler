# B299 — FM856 real-hardware four-drum onset crackle: scheduling diagnosis

**18 December 2026; source/evidence review only.** **NO new FWSC, device write, rollback, firmware approval, or project upload.** This is a scoped engineering hypothesis and controlled measurement plan, not a confirmed physical timer trace.

## Physical observations

Owner installed byte-pinned FM-1_856, candidate SHA-256 `178024628fdf28d327d434feff31654a76fd7c38181e103614e7b95f9980d4dc`. Web Companion 0.3.33 complete-project capture now works after B298 removed the final FM855-only exported archive allowlist.

- With drum material engaged: CTL=29, OPS=3088, MIX=2682, TOT=5803, LATE=1, FLIP=6, VPEK=6; footer **DUAL CORE**; audible crackling/distortion.
- With drum tracks cleared: CTL=30, OPS=2251, MIX=2678, TOT=4964, LATE=0, FLIP=0, VPEK=6; footer **DUAL CORE**; owner reports **clean audio**.
- Adding lanes one by one, **three active drum lanes clean, fourth lane begins crackling**. Exact first failing pad/lane and its before/after per-lane timing have not yet been captured.
- Screen was in POLY for high readout and CHORD for drums-cleared readout, while owner reports identical arp note pattern. Therefore treat deltas as indicative, not guaranteed matched live-buffer CPU timing.
- At 44.1 kHz, 256 audio frames span ~5804.99 µs. Under the reported timing interpretation, 4964 leaves ~841 µs nominal margin and 5803 leaves ~2 µs. Separately, B251 uses a provisional 5ms half *worker gating* threshold, distinct from the actual ~5.805ms DMA-buffer period. Do not conflate.
- The +839µs TOT change is almost exactly the +837µs OPS change; MIX remains within 4µs. OPS is an original firmware profiler bucket, not guaranteed pure FM arithmetic. CPU0-side drum dispatch, state snapshot, mailbox join/wait and fallback may be measured there, requiring instrumented confirmation.

The owner also supplied a privately shared complete project archive, inspected read-only in the assistant sandbox but **NOT staged or committed**. It passed ZIP CRC, outer member hashes and nested BBP1 CRC, had 8 TLV sections and FM-1_856 sound-source identity. The seven sound member hashes matched the earlier verified FM855 backup, so the saved sample content was unchanged. The saved drum section had five nonmuted programmed pads (32+4+4+10+10 hits = 60 across two bars), including simultaneous tick events. It was a *different snapshot* from the exact 3→4-lane transition, so no pad-specific failure can be claimed. Pad6/7/8 choke-group behavior makes raw concurrent-trigger count different from active drum voice count.

## Exact architecture discrepancy relative to 'balanced dual core'

Reviewed B288 transform `scripts/b288_drum_only_source_edit.py` and B290/B295 integration paths show CPU1 does a 64-frame detached drum-mix job; CPU0 retains **all six FM voices plus Bass**, A/B/C, main mixer/FX and output servicing.

The currently compiled `b250_render` sequence is:

1. CPU0 snapshots `b275_shadow` (580B from `scripts/b275_source_edit.py`) and sends CPU1 a 64-frame drum job with a digest.
2. CPU0 renders only `b250_voice(v[0],o[0])`.
3. CPU0 **joins/waits for CPU1 job completion and checks digest**.
4. CPU0 renders `v[1..6]` (six remaining FM/Bass voices), then original mixing/FX continues.
5. Repeats this four times for one 256-frame DMA half.

That is **not full FM/drum overlap**; only one FM voice is worked during CPU1's job. With a silent first FM voice, even less useful CPU0 work overlaps. The B288 source comment says this order was deliberate because joining after seven FM voices could exceed the provisional 1ms worker timer before observing ACK (even if worker had finished). This reveals a scheduling/timestamp-design constraint, not proof of a failed CPU1.

Worker transport `hardware/ac791n/project/b251_transport.c` defines `JOB_TICKS=24000` (~1ms at 24MHz) and `HALF_TICKS=120000` (~5ms). On worker timeout, `join()` attempts `b251_quiet()` then returns QUIESCENT for CPU0 serial drum fallback, or FATAL if retirement fails. Digest discrepancy similarly retires worker. The B265 status footer in `scripts/b265_live.c` prints **DUAL CORE** when `enabled` is true; it is **not** per-job wall-clock duration or proof that every job met its deadline. On a durable B251 failure the footer would normally transition toward SINGLE/WORK, but a near-1ms successful worker can still force CPU0 to wait and miss the enclosing audio half period. Physical CPU1 ACK/retirement evidence from the owner's live run is not yet captured.

Per worker task there are also additional CPU0 580-byte snapshot copies, repeated FNV hashes of the 580B drum shadow and 256B output bus, state commits and memory fences. At four jobs/half these non-DSP costs can be significant. Both cores may also contend for instruction/sample flash or SRAM bandwidth; physical bus stall contribution is **a hypothesis**, not established.

**Previous B289/B291/B292 PASS** validated emulator render/state integrity, 4/16 drums and 128 silent CPU1 job acknowledgements. These are not calibrated physical 1ms/5.805ms deadlines. The first tests and current overload are therefore not contradictory.

## Highest-value next physical comparison (no firmware write)

With the original complete backup retained and unchanged song/FX/ARP settings:

1. With normal FM856, keep CPU1 DUAL CORE, reset performance peaks and observe a short run with 3 drum lanes, then 4. Record CTL/OPS/MIX/TOT/LATE/FLIP, whether footer stays DUAL CORE or changes SINGLE/WORK, and exact pad/voice added fourth.
2. Optional one-session control: reboot **holding physical SELECT through startup splash** (B265 prepare uses held SELECT to suppress automatic CPU1 activation for that boot). Confirm footer **SINGLE CORE** after start; do **not** perform SAVE or restore/write operations. Run the same short 3/4-lane pattern and compare peak values; a normal power cycle restores default activation. Stop if boot enters recovery or the device acts unexpectedly.
3. If SINGLE CORE is unexpectedly cleaner or lower TOT, treat cross-core dispatch/wait/cache contention as priority. If SINGLE CORE is worse, CPU1 is providing some benefit but not enough parallel overlap/worker throughput. If footer transitions SINGLE/WORK with four lanes, investigate timeout/fallback/retirement first.
4. Never use heavily overloaded Wob as the initial restart/reset experiment. Avoid repeating SAVE, transfer or flash actions on an unbacked working song.

## Targeted next instrumentation, before changing scheduling

A future **separately audited** firmware diagnostic should sample with minimal overhead in SRAM (no LCD redraw/audio-path USB): for each 64-frame job capture max CPU0 snapshot+digest cost, CPU0 join wait, CPU1 actual worker start/end elapsed, seq/ack age, successful joins, QUIESCENT fallback count, first failure, worker work/drum-voice count and 256-frame CPU0 end-to-end duration. Read/display results only after playback has stopped. Need compare 0/3/4 pads and single-core control. No relaxation of 1ms/5ms guards or audio/flash hold requirements to make a test pass.

Potential later optimization depends on measurements: increase useful CPU0 FM overlap with CPU1 while keeping a correctly timestamped bounded ACK/deadline guard, reduce per-64-frame snapshot/hash repetition or test a longer detached render batch only with proven RAM/timing budget. Never discard FM/Bass voices, samples, pad polyphony, FX or project compatibility as a workaround.

**No new firmware is warranted on this evidence alone.** We have established a real fourth-lane audible onset and a plausible structural lack of overlap. The next step is isolate CPU1 wait versus work versus fallback with controlled live evidence.

## Owner control update: both single and dual crackle on MANUAL drum pads

The owner confirmed that switching off CPU1 at startup **does not eliminate crackling when live drum pads are triggered** with the project running. Dual-core also played the existing sequenced project more cleanly than the initial overloaded observation: CTL=34, OPS=2674, MIX=2648, TOT=5357, LATE=0, FLIP=0; footer DUAL CORE. Single-core, playing the same project without added manual hits, reported CTL=26, OPS=1988, MIX=3199, TOT=5216, LATE=0, FLIP=0. This is *not proof of CPU1 regression*: both modes can run the sequence cleanly, both crackle when new live pad hits are added, and independent peak buffers need not match.

**Exact B288 native source review of `main_b288.c` (within pinned B288 ZIP)**:

- The performance page prints `bb212_peak[0..2]` as CTL, OPS and MIX; `bb_fm_peak_us` as TOT; `bb212_late` and `bb212_flip`. `bb212_peak` copies the three `bb212_work[]` buckets **at the moment an all-time new peak TOT appears**, so the buckets refer to the same expensive buffer. They are *not* three separately peak-maximised samples.
- `bb212_work[0]` encloses per-block voice controls/FX prepare. `bb212_work[1]` encloses either the seven serial FM/Bass synth computations or **the complete parallel dispatch block**, including detached drum snapshot, `b250_render()`, CPU1 job submit/CPU0 one FM voice compute, join/wait, digest validation, drum state commit and remaining six FM/Bass voices. Therefore **OPS includes CPU1 overhead/wait; it is not 'pure FM oscillator arithmetic'**.
- `bb212_work[2]` encloses 64-frame final voice summing and `bb_sample_mix_one` / A/B/C/FX audio rendering; the name MIX does not exclude drums. The near-zero change in MIX between earlier drum-on/off captured peaks doesn't imply CPU1 idle.
- `bb212_late` increases whenever `bb_audio_service` spends more than `BB_AUDIO_HALF_US` in a buffer; `bb212_flip` increases when `bb_audio_free_half()!=half` after rendering. Both counters are *updated from the audio service regardless of what UI page is open*. The source resets them using `bb212_reset()` on certain new-FM-note or synth mode-change paths, **not on ordinary drum-page navigation**. Peak TOT also resets on those paths. Thus the owner can note baseline LATE/FLIP on Performance, tap drum pads on Drum page during PLAY, and return to Performance **without changing synth mode or triggering fresh synth reset** to inspect increments.
- `bb_sample_trigger` has a separate active-sample retrigger path that sets pending/short fade, whereas sequenced programming may impose different trigger patterns. In both serial/dual cases manual pads can add extra concurrent voice activity over the programmed sample tails.
- The actual drum and final audio path uses saturation/clipping and master/FX processing. **An audible crackle is not sufficient proof of a missed DMA deadline.** If pad hits produce crackle but LATE/FLIP remain unchanged, distinguish clipping/discontinuity from missed deadlines by trying the *same pattern/pad hits* with the DRUM channel level reduced by a meaningful amount, with FX otherwise unchanged. Volume-dependent disappearance supports a level/clip mechanism; persistence points back to timing/retrigger/state discontinuity (not conclusive alone).

**Recommended non-writing A/B test:** With original backed-up song, choose exactly the pad-hit combination that crackles. Establish current LATE/FLIP/TOT from Performance, trigger on DR page for 10–20 seconds, return to Performance and record counters without changing FM mode. Repeat with DRUM channel level reduced while leaving the number of simultaneous pad hits unchanged. Run on SINGLE then DUAL if needed, but do not repeatedly SAVE or flash. If deadline counters increase, target timing/offload; if counters stay zero and a lower DRUM level fixes artifacts, inspect gain staging/clipping before redesigning CPU1 scheduling. A complete hardware-trigger diagnostic can later latch peak/worker statistics on the Drum page, but this source review requires no new firmware.

## Confirmed manual-pad FLIP escalation — owner paired photographs (18 December 2026)

The owner clarified that the two most recent photos arrived out of order. They are from the same FM856 DUAL CORE project, with the normal sequencer playing, **before and after manually tapping drum pads**:

| Metric | Before manual pad hits | After manual pad hits | Delta |
|---|---:|---:|---:|
| CTL | 38 | 27 | -11 |
| OPS | 2580 | 2881 | +301 |
| MIX | 2667 | 2773 | +106 |
| TOT | 5291 µs | 5683 µs | +392 µs |
| LATE | 0 | 0 | unchanged |
| **FLIP** | **0** | **86** | **+86** |
| Footer | DUAL CORE | DUAL CORE | unchanged |
| Synth UI | CHORD / MAJOR, ARP UP | CHORD / MAJOR, ARP UP | unchanged |

The accompanying mixer photo shows DR=62%, A=54%, B=100%, C=100%, FM=56%, Bass=11%. So DR is *already* moderately attenuated; reducing the DRUM bus alone would not undo drum voice compute or manual hit/retrigger events. **FLIP is not a clipping meter**. In source, `bb212_flip` increments when `bb_audio_free_half()!=half` after the audio render, i.e. the CPU wrote a half-buffer whose ownership changed during service. This is a relevant buffer-ownership/deadline symptom even if `bb212_late` remains 0, because their update conditions are different; do not interpret LATE=0 as proof that buffers are timely. At 44.1kHz, the approximate 256-sample period is ~5805µs. Recorded TOT 5683µs leaves only ~122µs nominal margin; real-time phase/jitter can still cause the half owner to move.

The same user reports that *both CPU1-enabled and SELECT-boot single-core modes crackle when live drum pads are tapped*. The paired 0→86 FLIP photos are explicitly DUAL CORE only, **not independent evidence of 86 SINGLE CORE FLIPs**. This strongly implicates a shared live-trigger/load or audio servicing failure path, with added CPU1 coordination a secondary possible factor. A direct recheck in SINGLE CORE (before→after pad taps) would discriminate modes.

**Next low-risk physical test (no write):** Reset/record LATE/FLIP and TOT while project sequencer plays, tap the same pads 10–20s, return to Performance. If feasible repeat after reducing DRUM mixer level from 62% to ~25–30% without altering pad density; if FLIP still climbs while audio is quieter, prioritize audio timing/buffer ownership rather than pure gain clipping. Prefer one controlled short test per mode rather than repeated high-load hammering; retain backups. Only propose a separately audited diagnostic firmware after confirming original `bb_audio_service`, `bb_audio_free_half` and manual-pad trigger timing; it should timestamp buffer boundary transitions, CPU1 join cost, and first active-pad transition in SRAM with low overhead, avoid any USB or LCD calls inside audio IRQ, and never change 1ms/5ms guards, flash, storage, or feature counts by default.

This completes B299's empirical evidence, **not a firmware fix or hardware timing proof**.

## Confirmed SINGLE CORE pad-onset deadline failures (owner images IMG_7840 / IMG_7841, 18 December 2026)

The owner completed the independent single-core control with the *same project* using SELECT-disabled CPU1 at boot. Two new photos now establish a zero-event baseline followed by a live-pad stress result **in SINGLE CORE**, not just DUAL CORE. The source photos are user-provided, not packaged in the repository:

| FM856 SINGLE CORE | Before manual drum tapping | After manual drum tapping | Change |
|---|---:|---:|---:|
| CTL | 31 | 29 | -2 |
| OPS | 1,973 | 2,030 | +57 |
| MIX | 3,434 | 3,917 | +483 |
| TOT | 5,440 us | 5,978 us | +538 us |
| LATE | 0 | **145** | +145 |
| FLIP | 0 | **452** | +452 |
| Mode / ARP | CHORD, MAJOR, UP | CHORD, MAJOR, UP | same |
| Footer | SINGLE CORE | SINGLE CORE | same |

The nominal 256-frame / 44.1kHz audio half is ~5,805us, so single-core peak 5,978us **exceeds nominal sample deadline by ~173us**. This is consistent with an overloaded CPU0 drum mix path and an observed ownership failure during manual triggering. LATE is explicitly nonzero; FLIP is an audio-half ownership mismatch counter. Both failure counters also occur in a configuration where CPU1 is disabled, showing that **the core-crossing transport is not necessary for failure**.

For comparison, the prior **DUAL CORE** before/after live pad photos from the same project showed:
- before: CTL 38, OPS 2,580, MIX 2,667, TOT 5,291us, LATE 0, FLIP 0.
- after: CTL 27, OPS 2,881, MIX 2,773, TOT 5,683us, LATE 0, FLIP **86**.

The separate-mode stress tests had different session durations and non-identical pad hit timing, so **452 versus 86 is not a controlled rate or relative performance benchmark**. Nevertheless the dual-core snapshots have lower maximum audio time and lower absolute error counts. CPU1 offload appears beneficial, but it has not eliminated missed audio-half ownership with extra live pads. We cannot infer CPU1 job execution or meaningful exact capacity from footer alone. Contrast the two modes: in single core, the peak increase is mostly **MIX +483us**, not OPS +57us; in dual core, source profiler OPS also includes handoff/join and MIX remains lower. These bucket definitions support prioritizing the *drum mixing / trigger / buffer deadline shared path*, not treating an FM oscillator computation regression as primary.

**Next engineering gate (no firmware generated):** inspect the actual single- and dual-path \`bb_sample_trigger\`, \`bb_sample_mix_one\`, \`bb_audio_service\`, \`bb_audio_free_half\` and B288 \`b250_render\` call boundaries. Design a minimal SRAM-only native diagnostic to latch a low-overhead peak per 256-frame buffer, sample-counted manual trigger/retrigger events, active pads, CPU0 serial drum time, CPU1 worker elapsed, CPU0 submit/join wait, buffer half mismatch and first fault reason. Read it *after* rendering or on a diagnostic page; no blocking UI, USB or logging inside audio IRQ. Preserve existing musical functionality, eight-bit G.711 mixing and exact updater/rollback guard. Validate test probes via host/no-overhead baseline/emulator before proposing any target image. No need to ask owner to repeat further pad hammering at this stage. Current project has a separately verified complete FM855 baseline backup and the new FM856 project capture fix, but the fresh FM856 version copy/backups remain owner-controlled.

**Result:** confirmed common CPU0 audio-buffer deadline problem with manual pad hits, plus possibly secondary CPU1 handoff overhead; not evidence that CPU1 is idle. No code change or flash authorization from this documentation update.
