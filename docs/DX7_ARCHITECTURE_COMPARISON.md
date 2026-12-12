# DX7 architecture comparison — 10 December 2026

Owner reports another SysEx preset with fewer effects reached TOT 5911 us on the current FM837 test context. Exact preset, active voice count, individual phases, effects, duration and audible result unconfirmed. This is not a controlled synth-only test. Previous A-sequence mute nearly removed crackle (~5300 us), so retain combined workload hypothesis. FM835 all-tracks reference CTL28 OPS2208 MIX3409 TOT5647; OPS is ~39% and MIX ~60% of the recorded render maximum. MIX includes per-voice synth gain/fade/sum/headroom and all other engines and effects; it is not just samples and FX.

## Inspected B-Boy evidence
Exact B217 native main SHA b9ca3e7cf90f34d06c5e859f50e6fe3732a815512befc3a1a2fb4eb0120078c7; linked ELF SHA ab08156327e07a6f17b790ffd4f27a500aac7263d1bc1abd469a7f5a09226fab. bb_fm_render sequentially computes six synth voices and one bass voice in each of four 64-frame blocks, then per-sample mixes. bb_msfa_voice_compute at 0x0201d61c (1212 B) is in flash .text; both shared 256-byte scratch buses in .bss; sine and exp2 tables 8192 B each, frequency table 4100 B, in flash .text. .ram_text 10588 B against existing 24576 B linker ceiling; arithmetic difference 13988 B, NOT certified free for new stacks or code. Existing actual_link in scripts/stagebk9_factory_free.py compiles generated build/beta43_src/bboy_msfa_core.c, not historical beta33 core verbatim. Tracked beta33 implementation inspected for lineage only; exact generated core/header/tables must be exported/pinned before changing it. Original core based on MSFA, already block processing and quiet operator threshold. Do not assume generic Dexed rewrite will accelerate.

## External source survey
- https://github.com/zvenson/dxsloop — inspected main tree f4cca032ba34833556db866fcc6f78d674b8cedc, firmware/src/dx7_core.c and eng_dx7.c. Integer MSFA port, per-invocation modulation buses, dual-core DX7 parts and drums; developer reports near-equivalence to Dexed, not our measured throughput. 
- https://github.com/isod89/sloop-fm1 — inspected main tree bac9c05ea7627449405aa10e48da21d75b6c8c56, firmware/src/fm6_core.c and DUALCORE.md. FM6 hoists add/overwrite and modulation choice outside per-sample loops for nonfeedback operators; first active carrier initializes output, caller handles silence; private per-part scratch; Q15 sine and 32-frame blocks differ from B-Boy, so not a drop-in exact equivalent. Dual-core docs report real same-chip faults under USB traffic, corrupted mailbox function pointers, checkword/cache-line ownership, core hold/fallback, boot and fault handling. 
- https://github.com/andrerezemini/sloop-lab/tree/dualcore — inspected tree 3b83f31020f5579f226e12aec58aacd70486e536, DUALCORE.md. Author reports 31%->23% core-0 load in one unspecified pattern, not a matched B-Boy workload; tests single/dual/delayed/timeout jobs and bit-identical host renders. Low SRAM mapping differs from B-Boy; no assumption of reusable memory. 
- https://github.com/m-vave/fm1_open — official app/SDK and binary engine components; useful scheduling comparison, not fully inspectable DX7 kernel.
- https://github.com/asb2m10/dexed (Source/msfa/fm_core.cc and fm_op_kernel.cc), https://github.com/dirkenstein/MicroDexed, https://github.com/probonopd/MiniDexed — MSFA lineage and embedded references; different target architecture. Review licenses and attribution before incorporating any code.

## Recommended direction
B224 compressor detector source remains staged independently; no further native candidate or device action in this survey. Owner can upload existing B224 native result as a comparison if already built. Prioritise exact generated core export and native instruction analysis, isolate synth only vs full project using same preset, CHORD type, keys, voice peak, duration and reset, capture CTL/OPS/MIX/TOT, A mute/re-enable. Examine operator loop invariants and per-sample synth gain/fade/sum/headroom separately. Then design an independently staged dual-core feasibility experiment with private scratch, fixed job IDs/checkwords, bounded wait/fail-safe, no concurrent storage/USB writers, explicit core stop before boot/updater/flash and verified stacks, memory ownership and recovery. Start with small self-test before audio work, no changes to accepted mono/voice semantics, audio quality, sample rates, storage or current firmware. Consider split synth voices between cores, keep ordered bus/FX mixer on core0; do not render shared scratch concurrently or replay mutated state after timeout. Validate output/state equivalence, race behavior and actual target deadline; no assumed speedup. FM835 performance reference, FM830 functional baseline. No source implementation, native build or flash approval in this survey.


## Generated core export
B224 native and B225 offline package review passed separately. Read-only export of current generated C/header/tables and any existing native objects: `python3 scripts/beta226_export_generated_msfa.py`. Does not establish source-to-object equivalence; verify before changing kernel. No rebuild or device action.


## FM838 bass isolation — 10 December 2026
Owner FM838 B225 hardware report: no audible improvement over previous firmware with full workload; removing Bass eliminates crackling and TOT is approximately 5200 us. Exact full-load peak, CTL/OPS/MIX/LATE/FLIP, means of removing Bass (sequencer mute versus mixer mute or other), preset, active voice count, duration and reset not specified. Alongside earlier Sample A isolation (~5300 us, near-clean), this supports a combined load/deadline hypothesis, not a proven bass defect or independently measured bass-only cost. Reject FM838 as a performance improvement; retain exact FM835 as comparison parent, FM830 accepted functional reference, and all rollback/Companion identities. Preserve six synth voices plus bass, samplers, drums and FX.
Prioritise existing B226 generated MSFA source export, then inspect exact generated kernel and linked bass/FM call paths; verify source-to-object equivalence. Review bass as a candidate independent render job and compare against split synth voices on a second core, including ordering, shared scratch, state ownership, handoff overhead, timeout behavior, storage/USB exclusion, boot/recovery, and verified RAM/stack ownership. Bass off is not a direct measurement of its operator cost or a proof that moving bass alone yields ~700 us savings. No new candidate staged, no dual-core enablement, no firmware changes in this update. If a matched diagnostic is useful, capture full vs bass sequencer-muted/re-enabled CTL/OPS/MIX/TOT with same preset, keys, transport and original FX; distinguish mixer mute from disabling rendering. Avoid additional trial-and-error patches before exact kernel review.


## B226 actual generated core
See [private scratch proof](BETA226_PRIVATE_MSFA_SCRATCH.md). Exact objects equal and five tables match actual linked ELF; host serial/parallel equivalence test passed; native object review and core1 startup feasibility outstanding. No firmware changes linked.


## B226 native object / B227 job proof
See [B227 review](BETA227_VOICE_JOB_REVIEW.md). Baseline exact, private core relocations no shared BSS; transactional snapshot/commit/fallback host tests passed. Core1 startup, mailbox and physical timing remain unimplemented.


B228 fixed boot-only self-test source staged; no target proof or runtime parallel audio. See [B228](BETA228_CORE1_BOOT_REVIEW.md).


B228 guard STOP, no package. B229 isolates preboot while keeping FM835 main byte-identical; native proof pending. See BETA229_CORE1_ISOLATED_REVIEW.md.


B229 isolated preboot native guard passed; B230 offline package verified. See BETA230_FM840_PACKAGE_AUDIT.md. Physical core1 startup, hold and recovery pending explicit owner approval.


B231 visible gate preboot native guard and B232 offline package verified. Physical diagnostic pending. See BETA232_FM841_PACKAGE_AUDIT.md.


B233 native guard and B234 offline package review passed. Raw octave matrix diagnostic and rail readings pending physical test. See BETA234_FM842_PACKAGE_AUDIT.md.


## FM842 raw key and supply results
Owner FM842 B234 photo IMG_7806.webp: status9, rail hex 3 B (B is lowercase seven-segment b, not 6), raw OCT+ count000, total1F4=500, trailing000, reset01 00000001. Cold-reset gate passed; all raw sample iterations completed, no OCT+ detected. No core1 release indicated; rail gate independently would reject 3/11 instead of 7/15. Readings are register codes, not measured voltages. Upstream SLOOP fm1_sys.h and X0X issue21 report bootloader 3/11 (~1.40/1.26V), V15 static reverse engineering 7/15 (~1.60/1.38V), and dual-core memory corruption at lower rails on some units. Crucially FM-1 developers' wiki Clocks-and-Power (https://fm1-dev.github.io/wiki/Clocks-and-Power.html) records disagreement with November runtime-after-reset probe reporting 3/9; X0X issue21 also notes related chip datasheet PMU limits below 7/15 and failures after PLL retune. Do not characterize 7/15 as verified safe on this unit or change rails/clock based only on reverse engineering. Prioritize exact stock power-sequence and chip specification review and read-only clock/reset/rail diagnostics. Verify early input after normal LCD/input initialization or use explicit prompted test, rather than repeat blind scan variants. Keep core1 held until verified safe conditions; no firmware changes, no voltage changes, no flash. Actual FM842 audio/transfer acceptance still pending. Web 0.3.19 at b5f22a6: both CI workflows passed (49019233620 web, 49019233564 firmware). Physical transfers not tested.


B235: defer physical core1 activation (unresolved stock power evidence); exact serial first-carrier overwrite host proof passed. See BETA235_FM843_FIRST_CARRIER_REVIEW.md. No new boot/rail/clock changes.
