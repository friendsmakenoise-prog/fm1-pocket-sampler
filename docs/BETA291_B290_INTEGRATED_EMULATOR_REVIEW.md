# B291 — Full B290 integrated FM855-behaviour emulator review

**18 December 2026.** Source staged for Mac native emulator. Review only: NO FWSC, no physical device, no flash/USB, no change to project or sound banks. **B291 has not yet been executed on Mac.**

## Independently verified B290 upload

The uploaded `B290_DRUM_ONLY_FM855_DIAGNOSTIC_OVERLAY_NATIVE_REVIEW_ONLY.zip`, SHA-256 `e2760aec34fdd1fc9947de5a55a75884bbf06c0f28b6238393e0735569d534fd`, passes archive CRC with 37 unique members.

- Receipt `guards_pass:true`, native auto-core and fast resonant-filter overlays linked, 53 external aliases; **9/9** exact B288 CALL hook replacements.
- Original B288 parent application length 182,232 B, SHA-256 `88d4d9ed0a3f4cb9bf7aca778459f4dfde3e36aa115e3c2fbca990388b39ed0e`.
- Appended auto-core overlay: 2,688 B, SHA-256 `671272f65cde6f9f4dfb53a4406adc77a7a238729ff57adc150c289f0812abe9`.
- Appended resonant filter: 228 B, SHA-256 `82b089bd516b60aa88be6be3b7e39e900d63e9949afd1aa310c55dfffa413733`.
- Integrated review-only program: **185,148 B**, SHA-256 `3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304`.
- Independently checked that its first 182,232 B have **27 byte differences, all within precisely the nine permitted CALL instruction windows**. All nine source/target before/after instruction values match receipt; appended contents match both native ELF .text sections and their exact XIP start addresses.
- Both native overlays allocate **zero static RAM** (no .bss/.data/.ram_text/forbidden sections); B288 original **5,876 B free static RAM**, **2,804 B above 3,072 B reserve**.
- Remaining app-to-bank gap **166,820 B** (minimum 4,096 B).
- Host handoff: DONE/QUIESCENT/NO_JOB/DIGEST/FATAL PASS with seven local CPU0 voice blocks; filter host regression: 1,032,192 exact kernel output/state comparisons and >2 million clamp/residual checks.
- Firmware generated: **false**; flash approved: **false**. These reflect native review, not the measured physical system.
- The old FM855 Overloaded-project crackle, CPU1 WORK retirement and intermittent STOP/SAVE/idle reset remain unproven/unfixed.

## B291 purpose

The previous B289 nine-case emulator PASS exercised the **B288 base image**, before FM855 automatic-core and resonant-filter rebase. B291 now loads the **full, exact B290 combined image** while reusing the B289/B286 R2 emulator-only lifecycle harness. It verifies the native B288 parent is identical, all nine B290 call replacements are exact, both appended overlay ELF sections are correctly placed/hashed, no new static RAM is allocated, and the pinned boot hook at 0x0201cefe remains untouched.

Nine scenarios: serial versus parallel rendering for four and sixteen drums; the same with synthetic pad retriggers; deliberate CPU1 worker-result corruption. The B289 acceptance gates require four CPU1 drum jobs, four CPU0 snapshots, four ACKs, identical stereo audio and FM/drum state hashes, valid CPU1 retirement and first-error code 6 for the digest failure; zero unexpected audio fatal path.

**Boundaries:** The emulator test harness activates the CPU1 worker itself, so a passing B291 is **not proof of natural B265 auto-activation, unattended idle stability, SAVE journal correctness, physical pad detection or real-time 1ms/5ms deadlines**. It validates the integrated image's bounded DSP and transport behavior. Additional explicit idle/flash-guard lifecycle tests are mandatory before any suggested hardware installation.

## Mac instructions

Clean worktree required; do not discard local changes:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b291-integrated-drum-only-emulator-review

    python3 -m unittest discover -s tests -p 'test_beta291*.py' -q
    python3 scripts/beta291_integrated_drum_only_emulator_review.py --prepare-only
    python3 scripts/beta291_integrated_drum_only_emulator_review.py

If already on a local B291 branch, switch and pull `--ff-only` instead.

B291 locates the **exact** hash-pinned B288 R1 ZIP and B290 ZIP in their original `hardware/ac791n/build/B288_DRUM_ONLY_NATIVE_*/` and `B290_DRUM_NATIVE_REBASE_*/` paths (or Downloads). If a member is missing/changed, the test STOPs, never substituting another image.

The runner prints `UPLOAD:` followed by a fresh artifact path under `hardware/ac791n/build`. Upload `B291_INTEGRATED_DRUM_ONLY_EMULATOR_EVIDENCE_REVIEW_ONLY.zip`, **even on STOP**. Contains offline logs and receipt, no FWSC.

## Following gate

If all nine cases genuinely PASS and evidence is independently reviewed, prioritize a separate STOP/idle/flash-quiet lifecycle emulator plus watchdog transition test with the same exact B290 image. Existing hardware intermittence following additional musical layers and SAVE must not be called fixed. Before any new hardware firmware trial, a separately reviewed firmware wrapper, rollback and complete sound/project backup, consistent identity and protected regions, and explicit owner approval of the new exact firmware hash are required.
