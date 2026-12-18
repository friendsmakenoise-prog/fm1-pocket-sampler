# B289 — Exact B288 CPU0 FM/Bass + CPU1 drums emulator

**18 December 2026.** Offline-only. No FWSC, no device access, no firmware installation, no change to user's sounds or Companion.

## Actual B288 R1 upload: native evidence

Owner-uploaded `B288_CPU0_FM_CPU1_DRUM_ONLY_NATIVE_REVIEW_ONLY.zip` SHA-256:
`2f2faeb2c1175edefdc70e8bb37165752dc407f936a00a5ea4aa69b67b2c2c37`.

Independently checked:

- Valid ZIP CRC, 54 members and source SHA-256 receipt matches all 5 changed files.
- Real JieLi pi32v2 full ELF SHA-256 `c7098ca626d109dcb8fd14271f585cd5d6198f60b085a0a45a340e717f21acd5`.
- `.text` **170,996 bytes**, `.ram_text` 10,756 bytes, `.data` 480 bytes. Reconstructed loadable application **182,232 bytes**, SHA-256 `88d4d9ed0a3f4cb9bf7aca778459f4dfde3e36aa115e3c2fbca990388b39ed0e`.
- `_bss_end=0x01c1e90c`, actual free static SRAM **5,876 B**; requirement 3,072 B, margin **2,804 B**. The B284/B285 predecessor had 3,428 B free: **2,448 B recovered**, slightly more than the 2,440 B theoretical batch reduction due to linked section changes. This is *not* stack runtime high-water.
- Real `b251_batch=0x01c1e7c0`, 256B output bus, adjacent to unchanged 3,072B `b228_stack` ending at 0x01c1e7c0. B275 `b275_worker` at 0x02000772, `b251_compute` 0x0201e582, `b283_note_digest` 0x0201e572, `normal_loop` 0x02017562.
- Host B275 drum regression: **1,280,000 output samples**, **20,000 randomized blocks**, **2,858 quiet fallbacks**, no output or state mismatch.
- Actual generated B288 header host regression: **5/5** DONE, QUIESCENT, no job, digest rejection and fatal. Critically, one CPU0 FM voice executes before join, and the remaining six after join. This is a source/control-flow check, **not** a CPU1 wall-clock measurement.
- JieLi compiler issued 12 nonfatal warnings inherited from original source; native compile and ELF link completed. There are **no FM855 auto-core or filter overlays** in this ELF and no program accepted for flashing.

## What the B289 simulator will prove and cannot prove

Use **this exact B288 native application** at XIP address 0x02000120 and the real linked B288 symbols. Inject a *test-only*, memory-free B253 lifecycle emulator harness at 0x02040000, reusing the pinned B286 R2 nine-case logic. The actual B288 normal-loop call is at **0x0201cefe**, whose original instruction decodes to `bfea30d3` (call `normal_loop` at 0x02017562). This differs from B286/B285's hook and must never be guessed.

Nine emulator cases:
1. Serial 4 drum voices
2. CPU1 parallel 4 drum voices
3. Serial 16 drum voices
4. CPU1 parallel 16 drum voices
5–8. Serial/parallel 4 and 16 drum voices with synthetic pad-retrigger state
9. CPU1 parallel 4 voices with deliberate result digest corruption, expecting diagnostic code 6 (`WORK/DIGEST`), safe CPU1 retirement and serial audio/state fallback.

Acceptance requires B286's independent per-case trace, CPU0 main render, CPU1 worker and ACK, full stereo audio and FM/drum state digest parity, bounded breakpoint budget and zero unexpected fatal-path hits. No case is considered PASS merely because the emulator process exits successfully.

**Limitations:** These are bounded offline frames, not a true physical pad scanner, full song/Companion/project restore, STOP/idle long run, actual SAVE journal, 1ms job latency or 5ms DMA deadline. FM855 auto-core B265 and fast resonant-filter B271 are not rebased in this baseline. The actual FM855 overload and intermittent save/idle reset remain **unfixed**. A passing B289 is an architecture/parity gate, not proof it is better sounding or faster on hardware.

## Mac commands

From the repository with clean worktree:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b289-drum-only-emulator-review
    python3 -m unittest discover -s tests -p 'test_beta289*.py' -q
    python3 scripts/beta289_cpu0_fm_cpu1_drum_emulator_review.py --prepare-only
    python3 scripts/beta289_cpu0_fm_cpu1_drum_emulator_review.py

If this branch already exists locally, use `git switch feature/b289-drum-only-emulator-review` and `git pull --ff-only origin feature/b289-drum-only-emulator-review`. Do not overwrite uncommitted changes. The exact owner-uploaded B288 R1 ZIP is located automatically from the earlier `hardware/ac791n/build/B288_DRUM_ONLY_NATIVE_*/` build directory, at the build root, or in Downloads. A missing/mismatching hash is a STOP; do not substitute a different build.

The simulator requires the repository's existing pinned JieLi Docker native toolchain and v0.6.0 FM1 emulator. It can consume substantial CPU. On PASS or STOP it writes `B289_CPU0_FM_CPU1_DRUM_EMULATOR_EVIDENCE_REVIEW_ONLY.zip` in a new build folder and prints the exact `UPLOAD:` path. Upload that ZIP for independent inspection.

## Go/no-go after B289

- If emulator faults/parity mismatches: inspect exact raw logs, then fix the B288 architecture. Do **not** rebalance memory/rebase flash imagery yet.
- If emulator passes: separately inspect result trace and B288 worker source; then rederive **all nine FM855 overlay hook addresses** from actual B288 disassembly, confirm reset/flash/idle paths, check output-equivalence and app-to-bank gap, and propose a **review-only** native overlay rebase. The B285 addresses are stale on B288.
- Before any owner-approved new firmware: include exact FM854 rollback, complete song/sound backup, native/emulator verification, stress/STOP/idle and SAVE safety test plan, and explicit permission for the exact firmware SHA-256. Nothing in the B289 emulator approves flashing.
