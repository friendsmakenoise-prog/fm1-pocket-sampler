# B-Boy — current engineering checkpoint

**Updated 12 December 2026.** This is the single current-status entry point for the active development branch `feature/fm831-gates-stretch-209`. Historical reports describe the evidence available at their date; they do not supersede this checkpoint. Confirm actual installed firmware with the owner before device actions.

## Current status
| Item | Status |
|---|---|
| Accepted functional firmware | FM830 (B207/B208), owner 13/13 on 6 Dec; not a guarantee of worst-case audio performance |
| Diagnostic comparison | FM833 (B212/B213), hardware measured |
| Rejected experiments | FM832 (arithmetic), FM834 (dry-bus), FM836 (display snapshot), FM837 (sampler pair cache), all worse audible glitching; FM838 (compressor detector) no improvement |
| Performance comparison | FM843 (B235/B236), owner main crackling seems gone, TOT5395/OPS1990/LATE0/FLIP0, delay noise remains; FM835 prior reference |
| Next candidate | FX engine redesign proposed on FM843; source audit and design only, no candidate staged |
| Independent feature stream | FM831 (B209) recorded sampler gates, source implemented; native review pending; do not mix with B217 |
| Web Companion | 0.3.20 exact FM843 compatibility; both host CI workflows passed; physical transfer unverified |
| Source commit | [2aa021d](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/commit/2aa021db63968602d9a239a6e7b422db07186c29) |
| Host CI | [firmware PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48028096514), [web PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48028096491) at B217 source commit; exact owner-parent tests may skip in CI. B221 commit 3d22910: [firmware PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48512386077), [web PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48512386066). B218 commit f338873: [firmware PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48034873712), [web PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48034873727) |

## Native evidence and limits
[Beta 217 review](BETA217_FM835_AUDIO_PRIORITY_REVIEW.md) records uploaded ZIP hashes, actual ELF checks and completed parent comparison. FM835 has 173,916 B app (+260 vs FM833), 10,272 B static free (unchanged), 178,052 B gap to BBD1, 10,588 B fast SRAM and 15,360 B LCD buffers. Minimum static reserve 3,072 B and app gap 4,096 B; conditional margins 7,200 B and 173,956 B, not free sample storage. Runtime stack and deadline margin not proven. FM830 baseline: 172,968 B app, 10,304 B static free, 179,000 B gap. 1 MiB NOR; A/B/C each 76,800 bytes at 14.4 kHz (~5.33 s); existing journal 16 KiB is two transactional copies, not multiple independent projects. Do not allocate new NOR from app gaps or vendor VM.

## Latest hardware evidence
Owner FM843 B236 hardware result (12 Dec 2026, IMG_7807.webp): CTL27 OPS1990 MIX3375 TOT5395 FMUS5395, LATE0 FLIP0, CHORD USER, HELD4, VPEK6 HPEK6. Owner reports main crackling seems gone, remaining crackle apparently from delay (message wording 'cant hear' interpreted as 'can hear' in context). Relative to FM835 CTL28 OPS2208 MIX3409 TOT5647 LATE0 FLIP7: TOT -252 us (-4.46%), OPS -218 (-9.87%), MIX -34, nominal render-only deadline margin ~410 us against 5805 us; still 195 us above 5200 us stretch target. Phase sum5392 vs TOT5395. Previous peaks are exploratory, exact project/preset/settings, duration/reset, bass activity and full regressions not independently reconfirmed. Six-voice peak shown, not proof all six continuously active. Accept FM843 as preferred performance development reference, not unconditional full release acceptance; FM830 retains accepted functional status and FM835 rollback/reference. No further incremental CPU patches required now; dual-core deferred. User's report records their physical test, not retroactive flash approval.

Owner busy-project REWNDSYNTH benchmark, 9 Dec 2026: CTL 28, OPS 2208, MIX 3409, TOT 5647 us, LATE 0, FLIP 7; audible crackling slightly better. FM833 reference 5885 us/LATE1/FLIP104; rejected FM834 5842 us/LATE1/FLIP73. Peak reduction 238 us (4.04%) vs FM833 and 195 us (3.34%) vs FM834; nominal render-only margin 158 us vs 5805 us deadline, still 447 us above 5200 us target. Phase sum 5645 vs TOT5647 (2 us), consistent with improved diagnostic coherence. FLIP raw counts not exact underruns or rates, duration/reset/mode/FX/voice peak and full regression coverage not independently confirmed. Scheduling hypothesis strengthened but not isolated from diagnostic refresh reduction or proven root cause. FM835 preferred performance experiment, not full functional acceptance; FM830 remains accepted baseline.

Owner REWNDSYNTH benchmark, 10 Dec 2026: FM836 CTL 29, OPS 2213, MIX 3623, TOT 5868 us, FMUS 5868, LATE 1, FLIP 20; FMUS display fixed; audible crackling worse. Versus FM835 (5647 us, LATE0, FLIP7), +221 us (+3.91%), MIX +214, OPS +5, CTL +1; 63 us above nominal 5805 us half deadline, 668 us above target 5200. Phase sum 5865 vs TOT5868 (3 us). Display fix physically confirmed; reject FM836 as a performance/release candidate, preserve display work separately for later integration. Exact test duration/reset/mode/FX/voice peaks not independently confirmed; FLIP is a raw boundary observation count, not an underrun rate. MIX increase despite unchanged DSP source is not proof of specific cause; possible compiler placement, IRQ/scheduling or workload differences. FM835 remains preferred performance reference, FM830 accepted functional baseline. No new firmware or flash approval.

## Reproducible benchmark workload
Owner supplied complete FM830 V2 project archive and clarified K1 reset/CHORD stress method on 10 Dec. See [audio benchmark protocol](AUDIO_BENCHMARK_PROTOCOL.md) for exact archive fingerprints and matched-test procedure. Prior peaks are exploratory maximum searches, not controlled equal-duration trials.

Owner Sample A isolation: with Sample A sequencer muted, crackling reduced almost completely and peak TOT approximately 5300 us. Assuming same FM836 and comparable workload, relative to earlier 5868 us enabled benchmark this is ~568 us lower and ~505 us nominal render margin. Installed identity, exact mode, reset, duration, other metrics, repeated enabled control and six active voices not explicitly reconfirmed. Strong evidence that Sample A playback/trigger workload contributes, not proof of crossfade, flash access, filter or clipping as sole cause.

Owner FM837 all-tracks REWNDSYNTH benchmark: CTL33 OPS2217 MIX3672 TOT5922 us LATE7 FLIP47; audible crackling worse. Versus FM835 5647 us: +275 us (+4.87%), MIX +263, CTL +5, OPS +9; 117 us above nominal half deadline 5805, 722 us above target 5200. Phase sum 5922 exactly. Raw LATE/FLIP counts not rates, duration/reset/voice peaks not independently confirmed. Reject B222/B223 pair reuse for performance; host sample-read reductions and output/state equivalence do not establish target cycle savings. Additional cache checking/stack/compiled placement may contribute but causal cost not measured. Retain FM835 performance parent, FM830 accepted functional baseline; preserve FM837 exact compatibility and rollback for recovery.

Owner FM837 exploratory isolation results, all tracks enabled: A filter 0 TOT5864 us (-58 vs 5922), A tune 0 TOT5821 (-101), master compression off TOT5647 (-275). Owner also reports screen number refresh corruption while changing settings. This is consistent with inherited FM835 strip issue; B220 display fix not in FM837. Use same-strip TOT, settle display before recording; not confirmed which numbers corrupted. Exact test durations/mode/voice peak and audible result for each change not supplied; comparisons are approximate. Master off also selects alternate mix routing when drum comp zero, not isolated detector cost. Saved project has sidechain mode1, master100, drum comp0; live settings assumed comparable, not independently read.

Owner FM838 B225 hardware report: no audible improvement over previous firmware with full workload; removing Bass eliminates crackling and TOT is approximately 5200 us. Exact full-load peak, CTL/OPS/MIX/LATE/FLIP, means of removing Bass (sequencer mute versus mixer mute or other), preset, active voice count, duration and reset not specified. Alongside earlier Sample A isolation (~5300 us, near-clean), this supports a combined load/deadline hypothesis, not a proven bass defect or independently measured bass-only cost. Reject FM838 as a performance improvement; retain exact FM835 as comparison parent, FM830 accepted functional reference, and all rollback/Companion identities. Preserve six synth voices plus bass, samplers, drums and FX.

## DX7 architecture investigation
Owner observed another preset/fewer effects TOT5911 us; see [DX7 architecture comparison](DX7_ARCHITECTURE_COMPARISON.md) for source and linked evidence, same-hardware dual-core precedents and limitations. Prioritise exact generated MSFA core/linked kernel comparison and dual-core feasibility separately; B224 remains staged, not a new baseline.

Owner reports power cycling while holding OCT+ but no clearly visible diagnostic screen. Actual installed identity, USB/power state and normal boot/audio acceptance not independently reconfirmed. Source b229_preboot.c shows silent returns on reset read timeout, absent POR bit, other reset flags, OCT- veto or insufficient OCT+ polling; the visible diagnostic is intended to last 1500 ms after hold. No visible result is not evidence of a core1 start or failure. Suggested one unplugged cold power-cycle retry with OCT+ held before power-on until splash. If still absent, improve diagnostic observability (report skipped reset/key gate, longer result hold) without bypassing power/guard checks or initiating runtime audio. No new firmware or device action in this update.

## Next action
[FX engine redesign](BBOY_FX_ENGINE_REDESIGN.md) is the next requested creative workstream: resonant filter first, preserve gritty delay, separate compression/ducking, crush Mix/Insert, automatic tempo-locked shared Beat Repeat. Source audit identifies unused per-track duck amounts. Design-only; no implementation or flash request. Preserve exact FM843 first-carrier performance baseline, safety and archive compatibility. B209 gates remain queued.

Delay follow-up: exact B235 native main SHA b9ca3e7cf90f34d06c5e859f50e6fe3732a815512befc3a1a2fb4eb0120078c7 independently reopened. bb77 shared delay is 2560-byte 8-bit G.711 mu-law ring at 44.1k/8=5512.5 Hz, eight-frame input averaging, encoded feedback 0..78%, linear wet interpolation and fixed 60% wet return; 5-second maximum tail and conditional final 16384-frame fade. Potential effect-specific alias/quantization/saturation or retiming/tail discontinuity, not demonstrated cause of crackle. First-carrier change did not alter delay source. Suggested isolate at fixed tempo/mode, other tracks stopped, only synth delay send, compare delay off vs single repeat (feedback zero), then normal feedback and let tails finish. Do not interpret LATE/FLIP zeros as proof all glitches absent; FLIP raw boundary count. Keep delay quality issue separate from general load optimisation. No new firmware, storage or electrical changes. Prioritize B209 gates/cross-bar playback rebase onto exact FM843 once baseline is confirmed; preserve six voices and existing compatibility. Web 0.3.20 B236 commit both CI workflows passed: 49029234968 web and 49029234904 firmware; physical Companion transfers not yet reported.

No new build or flash request. FM843 preferred performance reference, FM830 functional baseline; keep FM835 exact rollback and prior diagnostic work. Next feature candidate requires exact FM843-native MSFA pin, B209 source rebase and full native/package guards, plus Companion compatibility.

## Priorities
1. Audio deadlines and audible performance: retain six voices, effects and original FM833 DSP; target <=5200 us peak, nominal half deadline ~5805 us. Compare same REWNDSYNTH project, mode, FX, duration and reset state; CTL/OPS/MIX/TOT, LATE, FLIP, audible outcome, screen-open/closed separately. FLIP is not exact underruns. FM835 owner reports modest audible improvement; scheduling root cause not isolated.
2. Finish B209 gate durations and cross-bar playback after appropriate baseline, then coherent piano-roll/transport refinements.
3. Named projects/patterns and MPC-style arrangements within proven storage; MIDI, resampling, flexible storage and on-device stretch subject to verified headroom.
4. Web Companion refinements, offline editing and library; native desktop tools retained.

## Reading map
- [Mandatory safety and development rules](../AGENTS.md)
- [FX engine redesign](BBOY_FX_ENGINE_REDESIGN.md)
- [Firmware roadmap](BBOY_FIRMWARE_UI_ROADMAP.md) and [Web roadmap](BBOY_WEB_ROADMAP.md)
- [FM830 owner acceptance and package audit](BETA208_FM830_PACKAGE_AUDIT.md)
- [B223 package audit](BETA223_FM837_PACKAGE_AUDIT.md)
- [B222 sampler pair review](BETA222_FM837_SAMPLER_PAIR_REVIEW.md)
- [B225 package audit](BETA225_FM838_PACKAGE_AUDIT.md)
- [B224 compressor detector review](BETA224_FM838_COMPRESSOR_DETECTOR_REVIEW.md)
- [B236 FM843 package audit](BETA236_FM843_PACKAGE_AUDIT.md)
- [B235 first-carrier review](BETA235_FM843_FIRST_CARRIER_REVIEW.md)
- [B234 FM842 package audit](BETA234_FM842_PACKAGE_AUDIT.md)
- [B233 raw octave matrix gate](BETA233_CORE1_RAW_KEYS_REVIEW.md)
- [B232 FM841 package audit](BETA232_FM841_PACKAGE_AUDIT.md)
- [B231 visible core1 boot gates](BETA231_CORE1_VISIBLE_REVIEW.md)
- [B230 FM840 package audit](BETA230_FM840_PACKAGE_AUDIT.md)
- [B229 isolated core1 review](BETA229_CORE1_ISOLATED_REVIEW.md)
- [B228 core1 boot review](BETA228_CORE1_BOOT_REVIEW.md)
- [B227 voice job review](BETA227_VOICE_JOB_REVIEW.md)
- [B226 private MSFA scratch](BETA226_PRIVATE_MSFA_SCRATCH.md)
- [DX7 architecture comparison](DX7_ARCHITECTURE_COMPARISON.md)
- [Audio benchmark protocol](AUDIO_BENCHMARK_PROTOCOL.md)
- [FM836 package audit](BETA221_FM836_PACKAGE_AUDIT.md)
- [FM835 package audit](BETA218_FM835_PACKAGE_AUDIT.md)
- [FM833 parent package audit](BETA213_FM833_PHASE_PACKAGE_AUDIT.md)
- [FM831 gate source review](BETA209_FM831_GATE_REVIEW.md)
- [FM834 rejection evidence](BETA216_FM834_PACKAGE_AUDIT.md)
- [Project/sequence storage design](BETA209_PROJECT_SEQUENCE_STORAGE.md)
- [Historical handover](codex/ENGINEERING_HANDOVER.md) and [cleanup policy](codex/REPOSITORY_CLEANUP_PLAN.md)

Maintain this checkpoint whenever source/native/package/owner status changes. Keep versioned reports historical. Do not delete or move build dependencies or recovery material without inventory and proof. No device writes without explicit approval of exact image and action.
