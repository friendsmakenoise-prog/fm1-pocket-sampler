# B-Boy — current engineering checkpoint

**Updated 10 December 2026.** This is the single current-status entry point for the active development branch `feature/fm831-gates-stretch-209`. Historical reports describe the evidence available at their date; they do not supersede this checkpoint. Confirm actual installed firmware with the owner before device actions.

## Current status
| Item | Status |
|---|---|
| Accepted functional firmware | FM830 (B207/B208), owner 13/13 on 6 Dec; not a guarantee of worst-case audio performance |
| Diagnostic comparison | FM833 (B212/B213), hardware measured |
| Rejected experiments | FM832 (arithmetic), FM834 (dry-bus), both worse audible glitching |
| Performance comparison | FM835 (B217/B218), owner busy benchmark improved, residual crackling; full physical acceptance pending |
| Next candidate | FM836 (B220/B221), native SRAM guard PASS and offline package audit passed; physical test pending, DO NOT FLASH without specific approval |
| Independent feature stream | FM831 (B209) recorded sampler gates, source implemented; native review pending; do not mix with B217 |
| Web Companion | 0.3.16, exact FM836 compatibility staged; new CI and physical acceptance pending |
| Source commit | [2aa021d](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/commit/2aa021db63968602d9a239a6e7b422db07186c29) |
| Host CI | [firmware PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48028096514), [web PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48028096491) at B217 source commit; exact owner-parent tests may skip in CI. B218 commit f338873: [firmware PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48034873712), [web PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48034873727) |

## Native evidence and limits
[Beta 217 review](BETA217_FM835_AUDIO_PRIORITY_REVIEW.md) records uploaded ZIP hashes, actual ELF checks and completed parent comparison. FM835 has 173,916 B app (+260 vs FM833), 10,272 B static free (unchanged), 178,052 B gap to BBD1, 10,588 B fast SRAM and 15,360 B LCD buffers. Minimum static reserve 3,072 B and app gap 4,096 B; conditional margins 7,200 B and 173,956 B, not free sample storage. Runtime stack and deadline margin not proven. FM830 baseline: 172,968 B app, 10,304 B static free, 179,000 B gap. 1 MiB NOR; A/B/C each 76,800 bytes at 14.4 kHz (~5.33 s); existing journal 16 KiB is two transactional copies, not multiple independent projects. Do not allocate new NOR from app gaps or vendor VM.

## Latest hardware evidence
Owner busy-project REWNDSYNTH benchmark, 9 Dec 2026: CTL 28, OPS 2208, MIX 3409, TOT 5647 us, LATE 0, FLIP 7; audible crackling slightly better. FM833 reference 5885 us/LATE1/FLIP104; rejected FM834 5842 us/LATE1/FLIP73. Peak reduction 238 us (4.04%) vs FM833 and 195 us (3.34%) vs FM834; nominal render-only margin 158 us vs 5805 us deadline, still 447 us above 5200 us target. Phase sum 5645 vs TOT5647 (2 us), consistent with improved diagnostic coherence. FLIP raw counts not exact underruns or rates, duration/reset/mode/FX/voice peak and full regression coverage not independently confirmed. Scheduling hypothesis strengthened but not isolated from diagnostic refresh reduction or proven root cause. FM835 preferred performance experiment, not full functional acceptance; FM830 remains accepted baseline.

## Next action
[B221 package audit](BETA221_FM836_PACKAGE_AUDIT.md): native B220 guard passed; 10588 bytes SRAM identical to FM835, app 173868 B, static free 10272 B, gap 178100 B. Candidate and 11 rollbacks packaged review only; backup actual live sounds/project, verify new Web CI and obtain specific owner approval before controlled trial. No native rebuild needed. Compare same busy REWNDSYNTH patch/project/FX/mode CHORD SINGLE, duration and reset state; capture CTL OPS MIX TOT FMUS LATE FLIP VPEK HPEK and audible outcome. Confirm legible digits and settled TOT/FMUS agreement; separate normal page/diagnostics, control and FX tests. GAP/LCD telemetry remains deferred. FM830 accepted baseline, FM835 performance reference.

## Priorities
1. Audio deadlines and audible performance: retain six voices, effects and original FM833 DSP; target <=5200 us peak, nominal half deadline ~5805 us. Compare same REWNDSYNTH project, mode, FX, duration and reset state; CTL/OPS/MIX/TOT, LATE, FLIP, audible outcome, screen-open/closed separately. FLIP is not exact underruns. FM835 owner reports modest audible improvement; scheduling root cause not isolated.
2. Finish B209 gate durations and cross-bar playback after appropriate baseline, then coherent piano-roll/transport refinements.
3. Named projects/patterns and MPC-style arrangements within proven storage; MIDI, resampling, flexible storage and on-device stretch subject to verified headroom.
4. Web Companion refinements, offline editing and library; native desktop tools retained.

## Reading map
- [Mandatory safety and development rules](../AGENTS.md)
- [Firmware roadmap](BBOY_FIRMWARE_UI_ROADMAP.md) and [Web roadmap](BBOY_WEB_ROADMAP.md)
- [FM830 owner acceptance and package audit](BETA208_FM830_PACKAGE_AUDIT.md)
- [FM836 package audit](BETA221_FM836_PACKAGE_AUDIT.md)
- [FM835 package audit](BETA218_FM835_PACKAGE_AUDIT.md)
- [FM833 parent package audit](BETA213_FM833_PHASE_PACKAGE_AUDIT.md)
- [FM831 gate source review](BETA209_FM831_GATE_REVIEW.md)
- [FM834 rejection evidence](BETA216_FM834_PACKAGE_AUDIT.md)
- [Project/sequence storage design](BETA209_PROJECT_SEQUENCE_STORAGE.md)
- [Historical handover](codex/ENGINEERING_HANDOVER.md) and [cleanup policy](codex/REPOSITORY_CLEANUP_PLAN.md)

Maintain this checkpoint whenever source/native/package/owner status changes. Keep versioned reports historical. Do not delete or move build dependencies or recovery material without inventory and proof. No device writes without explicit approval of exact image and action.
