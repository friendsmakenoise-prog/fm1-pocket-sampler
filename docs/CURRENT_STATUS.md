# B-Boy — current engineering checkpoint

**Updated 8 December 2026.** This is the single current-status entry point for the active development branch `feature/fm831-gates-stretch-209`. Historical reports describe the evidence available at their date; they do not supersede this checkpoint. Confirm actual installed firmware with the owner before device actions.

## Current status
| Item | Status |
|---|---|
| Accepted functional firmware | FM830 (B207/B208), owner 13/13 on 6 Dec; not a guarantee of worst-case audio performance |
| Diagnostic comparison | FM833 (B212/B213), hardware measured |
| Rejected experiments | FM832 (arithmetic), FM834 (dry-bus), both worse audible glitching |
| Next candidate | FM835 (B217), native review ZIP received and audited in part; packaging and physical acceptance pending; DO NOT FLASH |
| Independent feature stream | FM831 (B209) recorded sampler gates, source implemented; native review pending; do not mix with B217 |
| Web Companion | 0.3.14, exact FM834 compatibility; FM835 allowlist pending packaging |
| Source commit | [2aa021d](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/commit/2aa021db63968602d9a239a6e7b422db07186c29) |
| Host CI | [firmware PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48028096514), [web PASS](https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/48028096491) at B217 source commit; exact owner-parent tests may skip in CI |

## Native evidence and limits
[Beta 217 review](BETA217_FM835_AUDIO_PRIORITY_REVIEW.md) records uploaded ZIP hashes, actual ELF checks and outstanding parent comparison. FM835 has 173,916 B app (+260 vs FM833), 10,272 B static free (unchanged), 178,052 B gap to BBD1, 10,588 B fast SRAM and 15,360 B LCD buffers. Minimum static reserve 3,072 B and app gap 4,096 B; conditional margins 7,200 B and 173,956 B, not free sample storage. Runtime stack and deadline margin not proven. FM830 baseline: 172,968 B app, 10,304 B static free, 179,000 B gap. 1 MiB NOR; A/B/C each 76,800 bytes at 14.4 kHz (~5.33 s); existing journal 16 KiB is two transactional copies, not multiple independent projects. Do not allocate new NOR from app gaps or vendor VM.

## Next action
Native review has been received. Independent exact FM833 SRAM comparison and package construction require the exact `Beta212_FM830_PHASE_Native_REVIEW_ONLY_DO_NOT_FLASH.zip` (SHA256 `7bdb8752e45926d8c466c3a4aa3e6f3a03978f5aedaa86d78529c29ade911695`) and `FM833_Beta213_PHASE_REVIEW_ONLY.zip` (SHA256 `928a551a5a1ddddac5838dbab39fc0c0f63b0494707044e26024f5b6da23272b`, contains pinned parent FWSC and rollback material); no new firmware generated or approved. Preserve all historical build artifacts and original audio/project backups. If a rebuild is needed:
```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short
# Stop if unexpected modifications; select active branch before pulling.
git switch feature/fm831-gates-stretch-209 && \
git pull --ff-only origin feature/fm831-gates-stretch-209 && \
python3 -m unittest discover -s tests/beta124 -p 'test_beta217*.py' -q && \
python3 scripts/beta217_fm835_audio_priority_review.py --link-review
```
Upload `Beta217_FM835_AUDIO_PRIORITY_Native_REVIEW_ONLY_DO_NOT_FLASH.zip`. Separate package audit, exact identity/CRC/rollback verification and explicit owner approval precede any flash. Never bypass native guards.

## Priorities
1. Audio deadlines and audible performance: retain six voices, effects and original FM833 DSP; target <=5200 us peak, nominal half deadline ~5805 us. Compare same REWNDSYNTH project, mode, FX, duration and reset state; CTL/OPS/MIX/TOT, LATE, FLIP, audible outcome, screen-open/closed separately. FLIP is not exact underruns. No scheduling root cause or improvement established yet.
2. Finish B209 gate durations and cross-bar playback after appropriate baseline, then coherent piano-roll/transport refinements.
3. Named projects/patterns and MPC-style arrangements within proven storage; MIDI, resampling, flexible storage and on-device stretch subject to verified headroom.
4. Web Companion refinements, offline editing and library; native desktop tools retained.

## Reading map
- [Mandatory safety and development rules](../AGENTS.md)
- [Firmware roadmap](BBOY_FIRMWARE_UI_ROADMAP.md) and [Web roadmap](BBOY_WEB_ROADMAP.md)
- [FM830 owner acceptance and package audit](BETA208_FM830_PACKAGE_AUDIT.md)
- [FM833 parent package audit](BETA213_FM833_PHASE_PACKAGE_AUDIT.md)
- [FM831 gate source review](BETA209_FM831_GATE_REVIEW.md)
- [FM834 rejection evidence](BETA216_FM834_PACKAGE_AUDIT.md)
- [Project/sequence storage design](BETA209_PROJECT_SEQUENCE_STORAGE.md)
- [Historical handover](codex/ENGINEERING_HANDOVER.md) and [cleanup policy](codex/REPOSITORY_CLEANUP_PLAN.md)

Maintain this checkpoint whenever source/native/package/owner status changes. Keep versioned reports historical. Do not delete or move build dependencies or recovery material without inventory and proof. No device writes without explicit approval of exact image and action.
