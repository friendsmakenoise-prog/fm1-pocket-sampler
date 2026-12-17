# B-Boy — current engineering checkpoint

**Updated 12 December 2026.** This is the single current-status entry point for the active development branch `feature/fm831-gates-stretch-209`. Historical reports describe the evidence available at their date; they do not supersede this checkpoint. Confirm actual installed firmware with the owner before device actions.

## Current status
| Item | Status |
|---|---|
| Accepted functional firmware | FM830 (B207/B208), owner 13/13 on 6 Dec; not a guarantee of worst-case audio performance |
| Diagnostic comparison | FM833 (B212/B213), hardware measured |
| Rejected experiments | FM832 (arithmetic), FM834 (dry-bus), FM836 (display snapshot), FM837 (sampler pair cache), all worse audible glitching; FM838 (compressor detector) no improvement; FM844 filter soft and crackles returned |
| Performance comparison | FM843 (B235/B236), owner main crackling seems gone, TOT5395/OPS1990/LATE0/FLIP0, delay noise remains; FM835 prior reference |
| Next candidate | B253 integrated lifecycle emulator review; B252 native guards 16/16 PASS; physical activation blocked |
| Independent feature stream | FM831 (B209) recorded sampler gates, source implemented; native review pending; do not mix with B217 |
| Web Companion | 0.3.23 exact FM846 support; both CI passed; physical transfer verification pending |
| Source commit | [2aa021d](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/commit/2aa021db63968602d9a239a6e7b422db07186c29) |
| Host CI | [firmware PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48028096514), [web PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48028096491) at B217 source commit; exact owner-parent tests may skip in CI. B221 commit 3d22910: [firmware PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48512386077), [web PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48512386066). B218 commit f338873: [firmware PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48034873712), [web PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48034873727) |

## Native evidence and limits
[Beta 217 review](BETA217_FM835_AUDIO_PRIORITY_REVIEW.md) records uploaded ZIP hashes, actual ELF checks and completed parent comparison. FM835 has 173,916 B app (+260 vs FM833), 10,272 B static free (unchanged), 178,052 B gap to BBD1, 10,588 B fast SRAM and 15,360 B LCD buffers. Minimum static reserve 3,072 B and app gap 4,096 B; conditional margins 7,200 B and 173,956 B, not free sample storage. Runtime stack and deadline margin not proven. FM830 baseline: 172,968 B app, 10,304 B static free, 179,000 B gap. 1 MiB NOR; A/B/C each 76,800 bytes at 14.4 kHz (~5.33 s); existing journal 16 KiB is two transactional copies, not multiple independent projects. Do not allocate new NOR from app gaps or vendor VM.

## Latest hardware evidence
Owner FM845 audition 13 Dec: more filter character, no visible mode readout and PRESETS rotation not making much difference. Actual B239 native archive reopened (SHA eb6f91c6be7441872722fe2dc2e94457e4f145aaac0f2651169b54ffe9ed6e14), exact main SHA 1c501680cae0d6a7d27bab1e44815e7963e3e39fa3d90a001cb2fe12e9e03ec2. Existing PRESETS encoder index6 is routed to mixer filter controls, but crossing Legacy/DJ silently refused if any six cutoff faders, old/new wet states or four filter LFO routes nonzero. Only single sign of accumulated encoder delta used. Label exists in small footer y225; reason for invisible readout not proven (could be UI refresh, not absent source). Exact active mode during owner's audition unknown. New candidate B241 proposed FM846: large header names LEGACY, SOFT, WARM, DJ, EXTREME (existing Q .707,1.4,2.4,3.2 with endpoint taper). PRESETS respects multi-detent input and clamps 0..4. Live switching via block-boundary request/active handover: DJ-to-DJ uses existing coefficient slew; crossing legacy boundary sets old wet target zero, waits for all six wet histories zero, changes engine then leaves one dry block to prime legacy pole, no overlap of two renderers. Faders and routes unchanged. Header indicates requested mode, footer SWITCHING FILTER while pending; mark logical strips0,8,9 on request/completion, not whole screen. Two added bytes of state (alignment may absorb), no extra per-sample code or change to existing coefficients/filter DSP, small block/UI overhead unmeasured. Recall still resets to legacy, 78-byte mixer schema unchanged; actual mode character and full-load performance pending hardware. FM843 remains preferred performance reference. Host C compiled and executed locally under UBSan from exact transformed main SHA fb7404084e9c01a3f8e930e63f516908b6b228dfe8ec772b266749c224e60c50: extracted actual control, prepare, bus and mixer renderer with encoder/display stubs and real FM845 kernel; all six active, FM LFO routed, tests for live legacy/DJ transitions, each name, multi-detent clamps, request cancellation, recall reset passed. Does not prove physical encoder, LCD raster, smooth audible transition or native timing. Native runner repeats old DSP tests plus control test, exact source pin, original guards and state extents. No new FWSC, no flash approval. FM846 Companion identity locked until package review, add exact support with reviewed package.

Owner FM844 B238 screenshot IMG_7808.webp: CTL29 OPS1990 MIX3818 TOT5839 FMUS5839 LATE1 FLIP30 VPEK6 HPEK3, CHORD USER; owner reports soft filter, volume LFO more effective, crackles return when altering LFO times. Versus FM843 TOT5395/MIX3375/OPS1990/LATE0/FLIP0: +444us (+8.23%), MIX+443, OPS unchanged, ~34us above nominal 5805us deadline. Workloads exploratory, actual RES mode (Legacy or 1–4), preset, active filters/routes, test duration/reset unknown. Reject FM844 as performance/creative baseline; retain exact FM843 parent. LFO-rate changes not proven sole cause; possible CPU deadline, UI timing, coefficient modulation or effect artifacts. FM844 preview source includes extra wet/state selection even in bypass, biquad only executes when wet>0. Previous LP minimum180Hz, HP max7500Hz, Qmax2; stronger DJ sweep requested.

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
[B245 offline emulator harness](BETA245_EMULATOR_REVIEW.md) validates original FM846/FM843/FM842 package hashes, collects startup and CPU1 gate traces with pinned emulator v0.6.0. Package preparation, tamper rejection and parser tests pass; emulator binary not available in assistant runtime. Run from repo root with B243 archive and optional B234 archive in Downloads:

    python3 scripts/beta245_emulator_review.py --run

Upload B245_Emulator_Evidence.zip. No physical device access, no flash approval, no power change. B244 host split passed again; actual CPU1 start and target timing not proven. Other FX and ARP work queued.

## Queued sequencer correction
[Recorded ARP piano roll](ARP_PIANO_ROLL_EDITING.md): expose and edit existing FM/Bass printed tick events at full timing resolution, preserve undo and recall. Source gap confirmed; not implemented yet. B241 filter review remains immediate next step.

## Priorities
1. Audio deadlines and audible performance: retain six voices, effects and original FM833 DSP; target <=5200 us peak, nominal half deadline ~5805 us. Compare same REWNDSYNTH project, mode, FX, duration and reset state; CTL/OPS/MIX/TOT, LATE, FLIP, audible outcome, screen-open/closed separately. FLIP is not exact underruns. FM835 owner reports modest audible improvement; scheduling root cause not isolated.
2. Finish B209 gate durations and cross-bar playback after appropriate baseline, then coherent piano-roll/transport refinements.
3. Named projects/patterns and MPC-style arrangements within proven storage; MIDI, resampling, flexible storage and on-device stretch subject to verified headroom.
4. Web Companion refinements, offline editing and library; native desktop tools retained.

## Reading map
- [Mandatory safety and development rules](../AGENTS.md)
- [B243 FM846 package audit](BETA243_FM846_PACKAGE_AUDIT.md)
- [B242 isolated filter controls](BETA242_FM846_FILTER_CHARACTERS_REVIEW.md)
- [B241 filter character controls](BETA241_FM846_FILTER_CHARACTERS_REVIEW.md)
- [B240 FM845 package audit](BETA240_FM845_PACKAGE_AUDIT.md)
- [B239 DJ filter revision](BETA239_FM845_DJ_FILTER_REVIEW.md)
- [B238 FM844 package audit](BETA238_FM844_PACKAGE_AUDIT.md)
- [B237 resonant filter preview](BETA237_FM844_RESONANT_FILTER_REVIEW.md)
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


## B246 next action (13 December)
[B246 CPU1 emulator probe](BETA246_CPU1_EMULATOR_PROBE.md): run python3 scripts/beta246_cpu1_emulator_probe.py and upload B246_CPU1_Emulator_Evidence.zip. Exact sparse fixture construction verified locally, actual emulator run pending. No hardware flash or rail change.


## B247 next action
[B247 persistent emulator worker](BETA247_PERSISTENT_EMULATOR.md): B246 startup verified, hold not modeled and zero injected misreads. Run `python3 scripts/beta247_persistent_emulator.py` and upload `B247_Persistent_Emulator_Evidence.zip`. No FWSC or hardware access. All FM846 features retained.


## B248 next action
[B248 actual DX7 emulator](BETA248_DX7_EMULATOR.md): run `python3 scripts/beta248_dx7_emulator.py` and upload `B248_DX7_Emulator_Evidence.zip`. Exact B233 and B242 native ZIPs required. No device access, no FWSC. B247 persistent jobs and two rejection cases passed; native DX7 probe not yet linked or run.


## B249 next action
[B249 matched transfer timing](BETA249_TIMING_EMULATOR.md): run `python3 scripts/beta249_timing_emulator.py` and upload `B249_Timing_Emulator_Evidence.zip`. B248 actual parallel synthesis and isolated fallback verified. B249 native timing pending. No device access or FWSC; physical power, halt and deadline unproven.


## B250 checkpoint
[B250 render integration](BETA250_RENDER_INTEGRATION.md): choose 32-bit transfer. Actual FM846 render seam host-tested; full transport and physical safety gate remain. No new FWSC, no physical activation, no new user test required until full native review.


## B251 next action
[B251 full native review](BETA251_FULL_NATIVE_REVIEW.md): run `python3 scripts/beta251_full_native_review.py` and upload `B251_FM846_FULL_NATIVE_REVIEW_ONLY.zip`. No FWSC, no physical activation. Exact B242 local source build required; native link and memory checks pending.


## B252 next action
[B252 exact-object native layout review](BETA252_NATIVE_LAYOUT_REVIEW.md): run `python3 scripts/beta252_native_layout_review.py` and upload `B252_FM846_NATIVE_LAYOUT_REVIEW_ONLY.zip`. B251 linked but guard STOP (three original COMMON symbols moved, mailbox alignment and RAM prefix failed); B252 preserves exact B251 objects and corrects only review linker ordering. No FWSC, no physical activation. Target relink pending.


## B253 next action
[B253 integrated lifecycle emulator review](BETA253_LIFECYCLE_EMULATOR.md): B252 native layout 16/16 PASS; exact-object and original RAM prefix verified. Run `python3 scripts/beta253_lifecycle_emulator.py` and upload `B253_FM846_LIFECYCLE_EMULATOR_EVIDENCE.zip` even on STOP. Temporary exact linked B252 application with emulator-only entry overlay; serial, parallel, corrupt digest, missing ACK and missing retirement cases staged. Actual target overlay link and emulator run pending. No physical activation, FWSC or device access. Flash path/IRQ, warm-reset/watchdog, power/physical hold and full project acceptance remain outstanding.


## B253.1 next action
B253 owner link STOP: compiler-generated undefined memcpy in standalone overlay. B253.1 supplies pinned overlay-local runtime helper and retains native build diagnostics. Run same `python3 scripts/beta253_lifecycle_emulator.py`; upload same evidence ZIP. Five cases and native target link still pending. B252 16/16 PASS unchanged. No physical activation.


## B253.2 next action
B253.1 native overlay link PASS, emulator serial startup incomplete at 160M instructions / 666ms. B253.2 extends budget and adds exact linked boot checkpoints and stop diagnostics. No test criteria, firmware or overlay changes. Run same lifecycle script; upload same ZIP, including STOP. B252 native PASS retained; physical activation blocked.


## B254 next action
B253.2 integrated emulator 5/5 PASS, B252 native 16/16 PASS. B254 introduces common flash retirement interlock, original B252 dormant start and region restrictions retained. Host guard tests 4/4 PASS; target relink pending. Run `python3 scripts/beta254_storage_recovery_review.py`, upload `B254_FM846_STORAGE_RECOVERY_REVIEW_ONLY.zip` even on STOP. No FWSC, no physical activation; reset/IRQ/physical hold/power and storage transaction proof still outstanding. See [B254 review](BETA254_STORAGE_RECOVERY_REVIEW.md).


## B254.1 next action
Exact uploaded B254 native ELF relocation review PASS; original STOP receipt unchanged. Seven unchanged objects, original RAM symbols and 10588-byte RAM prefix exact, sole compute address relocation accepted, six negative mutations rejected, 18 data pointers matched, 12 identified raw references wrapped. No owner rerun needed. Next integrated emulator storage interlock/reset review on exact B254; physical power/hold and IRQ/watchdog unresolved. [B254.1 evidence](BETA2541_EXACT_RELOCATION_REVIEW.md).


## B255 next action
Exact B254.1 native acceptance rerun PASS. B255 integrated emulator dispatch test staged: ten writer entry stubs (no NOR writes), dormant/active pending job/missing retirement/software startup re-entry. Run `python3 scripts/beta255_storage_emulator.py`, upload `B255_FM846_STORAGE_EMULATOR_EVIDENCE.zip` even on STOP. Host overlay syntax checked; native overlay and emulator pending. No FWSC/device access or physical reset/IRQ/power approval. [B255 review](BETA255_STORAGE_EMULATOR.md).


## B256 next action
B255 4/4 emulator PASS, raw logs verified. B256 stages real raw-read/JEDEC guarded dispatch + Timer5 IRQ-window evidence + bounded read-only P33 capture in emulator, with existing writer stubs. Run `python3 scripts/beta256_physical_prep.py` and upload `B256_FM846_PHYSICAL_PREP_EVIDENCE.zip`. Physical activation/power/IRQ/real reset not approved; three OTA read sites rely on enclosing recovery path. No FWSC. See [B256 review](BETA256_PHYSICAL_PREP.md).


## B256.1 next action
B256 static IRQ/read inventory PASS; host Mac syntax STOP on ELF section attribute. B256.1 uses Mach-O section declaration for Apple host only, preserving original target section. Representative declaration syntax checks PASS on both targets; full native build/emulator not run. Same `python3 scripts/beta256_physical_prep.py` and evidence ZIP. No physical activation.


## B257 next action
B256.1 4/4 PASS, exact ZIP and log hashes checked. B257 single-core boot-only read-only diagnostic source staged, no CPU1 release or clock/rail changes. Run `python3 scripts/beta257_physical_diagnostic_review.py`, upload `B257_FM846_PHYSICAL_DIAGNOSTIC_REVIEW_ONLY.zip` even on STOP. Native review pending, no FWSC/flash approval. Physical power and reset/IRQ proof outstanding. See [B257 review](BETA257_PHYSICAL_DIAGNOSTIC_REVIEW.md).


## B257.1 next action
B257 native link succeeds but original RAM layout guard STOP (204 moved/mismatched entries, input scanner -32 B). Reject candidate. B257.1 links an isolated boot diagnostic against exact unchanged B254 parent, only a single existing show_normal call redirected; no original main recompilation or new static RAM. Run `python3 scripts/beta2571_isolated_diagnostic_review.py`, upload `B2571_FM846_ISOLATED_DIAGNOSTIC_REVIEW_ONLY.zip`. Host/target link pending; no FWSC/flash approval. See [B257.1 review](BETA2571_ISOLATED_DIAGNOSTIC_REVIEW.md).


## B257.2 next action
B257.1 native layout PASS, exact composite independently reconstructed. Reject diagnostic ABI: original LCD routine specialised to two args, P33 read return unused by parent, full core value masked in linked overlay. Corrected local P33 capture, LCD ABI and volatile core snapshot, host syntax PASS. Run `python3 scripts/beta2572_isolated_diagnostic_review.py`, upload `B2572_FM846_ISOLATED_DIAGNOSTIC_REVIEW_ONLY.zip`. Native link and ABI review pending, no FWSC or physical activation. See [B257.2 review](BETA2572_ISOLATED_DIAGNOSTIC_REVIEW.md).


## B258 next action
B257.2 exact diagnostic evidence accepted for packaging review only. Run `python3 scripts/beta258_diagnostic_package_review.py --package-review-only`, upload B258_FM847_DIAGNOSTIC_PACKAGE_REVIEW_ONLY.zip. FM846 package required, actual packaging pending, no flash approval. Proposed FM847 identity; CPU1 stays held. See BETA258_DIAGNOSTIC_PACKAGE_REVIEW.md.


## B259 next action
Owner confirms FM847 B258 physical diagnostic and normal B-Boy boot. P33 0B/1B, valid F, no errors, core held. Proposed B259 opt-in stock V15 power setup and 64 detached transport jobs before audio, no automatic start, no PLL change; review only, no FWSC. Run `python3 scripts/beta259_core_activation_review.py` and upload B259_FM847_CORE_ACTIVATION_REVIEW_ONLY.zip. Exact stock evidence, linked instruction review and physical package approval pending. See BETA259_CORE_ACTIVATION_REVIEW.md.


## B259.1
B259 owner power mock PASS; Mac host syntax STOP on JieLi operand width. Host-only syntax macro corrected, GCC/Clang Linux syntax and mock execution PASS. Original target delay unchanged. Same `python3 scripts/beta259_core_activation_review.py` and B259_FM847_CORE_ACTIVATION_REVIEW_ONLY.zip upload. No target link or stock evidence yet; DO NOT FLASH.


## B260 next action
B259.1 native PASS, authentic V15 recovered and stock call operands match published helper mapping. FM848 exact offline review package created, candidate SHA bd01e40cfad6e15bf3fea5e5255f1c48db0a728c51603b77fc3d6c3c43e81ed6. Both FM847 and FM846 exact rollbacks included. No device access or approval to flash yet; physical supply stability and recovery remain unproven. See [B260 review](BETA260_FM848_ACTIVATION_PACKAGE_REVIEW.md). No further build required for this exact candidate.


## Web Companion 0.3.24 — FM849 benchmark compatibility
Explicit FM849 allowlist for existing packed bank/drum restore, song, archive/capture. FM847/848/850 and unknown identities remain locked. No wire or schema change; FM831 extension remains restricted. Host regression tests added; CI pending, physical transfer unverified. Prepare benchmark using single-core boot; guarded storage operations can retire CPU1, and onboard LOAD may also retire it after reboot. Confirm C1 ON and rising ACK before measuring, report retirement instead of bypassing guards. FM848 physical activation 64/64 and normal operation owner-confirmed; FM849 live DSP physical result pending. Local B261 patch remains outside GitHub history.


## Web Companion 0.3.25 — FM850 deferred activation
Explicit FM850 allowlist for existing packed bank/drum restore, song and archive/capture. FM847/848/851 and unknown identities remain locked; no protocol or schema changes. Restore benchmark before CPU1 activation; no transfers during initial active test. Host CI and physical FM850 transfer verification pending. FM850 B264 candidate SHA ae040acc0a3222e0813066deae38e0b6e6cf35c6e39fce41464c96975c8c2c22, owner approved test; extracted exact FM849 rollback. B263 source patch remains local, no firmware binaries committed.


## Web Companion 0.3.26 — FM851 automatic activation
Explicit FM851 allowlist for existing packed bank/drum restore, song and archive/capture. FM847/848/852 and unknown identities remain locked; no protocol or schema changes. Restore benchmark before first musical action and stop playback before transfers. Host CI and physical FM851 transfer verification pending. FM851 B266 candidate SHA d946dac78d8c81e0cc0b4e6e864bf610be21ec7eea18ead74a5654c46da4553c, owner approved hardware test; exact FM850 rollback extracted. B265 source patch remains local, no firmware binaries committed. Automatic activation and post-flash restart are not yet physically verified.


## Web Companion 0.3.27 — FM852 FX insert trial
Explicit FM852 allowlist for existing packed bank/drum restore, song and archive/capture. FM847/848/853 and unknown identities remain locked; no protocol or schema changes. FM851 automatic activation reported working on first press and sustained by owner. Restore benchmark before first musical action and stop playback before transfers. Host CI and physical FM852 transfer verification pending. FM852 B268 candidate SHA 4bce752674dfafa8802d625dbda8acf70d8f3df77924f42a452ca9a30fa77ccd, owner approved hardware test; exact FM851 rollback extracted. B267 source patch remains local, no firmware binaries committed. Physical FX performance, audio equivalence and peak stack usage remain unverified.


## Web Companion 0.3.28 — FM853 resonant filter profiling trial
Explicit FM853 allowlist for existing packed bank/drum restore, song and archive/capture. FM847/848/854 and unknown identities remain locked; no protocol or schema changes. FM852 owner reports overload with filters pushed (TOT 6083, LATE 22, FLIP 96); FM851 is the working rollback baseline. FM853 restores FM851 DSP and adds sparse resonant-filter profiling, not Legacy or wet/dry timing. Profiler overhead affects total runtime. Restore benchmark before first musical action and stop playback before transfers. Host CI and physical FM853 transfer verification pending. FM853 B270 candidate SHA 3ccb9502741f006f17e736bf782d1f4f4426fbd52d2a56b1aea89515407d5289, owner approved hardware trial; exact FM851 rollback verified. B269 source patch remains local, no firmware binaries committed. Physical timing and peak stack usage remain unverified.


## Web Companion 0.3.29 — FM854 resonant filter fast-path trial
Explicit FM854 allowlist for existing packed bank/drum restore, song and archive/capture. FM847/848/855 and unknown identities remain locked; no protocol or schema changes. FM853 hardware profiling: original TOT 4917, bypassed 4922, filters pushed 5920, RES AVG 1002 us, N1222, LATE 6. FM854 B272 uses FM851 baseline with stable fully wet resonant filter fast path, original transition routine, no profiler. Delay unchanged. Restore benchmark before first musical action and stop playback before transfers. Host CI and physical FM854 transfer verification pending. FM854 B272 candidate SHA 6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf, owner approved hardware trial; exact FM851 rollback verified. B271 source patch remains local, no firmware binaries committed. Physical performance, audio equivalence and peak stack usage remain unverified.


## Web Companion 0.3.30 — FM855 experimental identity gate

Adds exact FM855 to existing song/archive/complete-project/packed-bank/drum/pad identity allowlists, without altering transport/schema or the FM831 gate-stretch exception. FM847/848, FM856 and unknown identities remain blocked. Regression tests updated; CI and physical FM855 transfers pending. B278 R3 emulator evidence SHA-256 `ea8029cc85e11897419fcd151f7aee4934c561421d8d97c8fd7035f02030fc70` passes serial/parallel DSP-state equivalence at 4 and 16 drums with genuine CPU1 worker hits; it does **not** prove sustained real-time deadlines. FM855 B277 candidate SHA-256 `1967d6ceeeb04f4a0b861ee5404e76d9ff70291d60ff0d330a875422ebba800e` remains **REVIEW ONLY — DO NOT FLASH** pending explicit owner approval. Exact FM854 rollback SHA-256 `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf`. Post-export PLAY reset and filter-character persistence remain open.


## B281 FM855 owner-approved hardware trial and Web 0.3.31 (17 December 2026)

Owner explicitly approved experimental flashing of exact B277 FM855 SHA-256 `1967d6ceeeb04f4a0b861ee5404e76d9ff70291d60ff0d330a875422ebba800e` with exact FM854 rollback SHA-256 `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf`. B280 passed offline preflight; this is not a physical timing or transfer PASS. The B281 trial package keeps binary contents identical and merely renames the approved candidate for the download. The original B280 receipt's `flash_approved:false` is historical pre-approval provenance, not a contradiction.

Companion Web 0.3.31 is pushed: FM855 exact identity for existing guarded bank/16-pad/complete-project/song flows, trial-specific restoration-before-playback copy, local launcher `scripts/start-bboy-companion-fm855.sh`, and offline host identity/sampler regression tests. No USB protocol, storage layout or destructive-write engine changes. Physical FM855 restoration and hardware timing remain to be tested. User must retain an independently verified complete project, run Web Companion only on an idle machine after installation, restore changed sounds and reboot before RAM song recall. Never power off during drum recovery. See `docs/BETA281_FM855_OWNER_TRIAL_COMPANION.md`. Filter-mode persistence and post-export PLAY reset remain open.
