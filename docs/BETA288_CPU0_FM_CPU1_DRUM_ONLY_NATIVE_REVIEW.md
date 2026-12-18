# B288 — CPU0 FM/Bass, CPU1 drums-only 256-byte worker (native review)

**Date:** 18 December 2026. **Status:** SOURCE PREPARED / NATIVE MAC BUILD NOT YET VERIFIED. No firmware or .fwsc produced. Do not flash. Branch: `feature/b288-cpu0-fm-cpu1-drums-native-review`.

## Why this experiment

B282 compared two main task arrangements: all six FM voices on CPU1 vs drums/sample lanes on CPU1. Naively doubling the remote FM batch failed the 3072-byte SRAM reserve. CPU0 synth / CPU1 drums and samples was more RAM-promising but required physical timing proof.

The owner has now observed:
- A new light project accepts physical drum pads without obvious CPU1 retirement.
- The previous Overloaded project shows CPU1 retreat to SINGLE / WORK with heavy crackling when workload is high.
- A save-associated reset recurred **after more musical layers were added**, while earlier immediate PLAY after SAVE and other idle/SAVE sessions worked normally. This remains an **intermittent fault**, not proof that SAVE causes every reset or that the load alone causes it. Current installed firmware: FM855; no new flash approved.
- B287 source SAVE→PLAY review passed 14 checks and the B265 original host policy tests, but did not find a physical root cause. A fresh B286 R2 emulator pass is still needed. Neither should be misreported as a physical fix.

## B288 genuine layout change

- **CPU0** renders all six FM voices and the Bass synth using the original `bb_msfa_voice_compute` API. It still owns sample tracks A/B/C, mixer, filters, effects, transport/IRQ, MIDI and DMA output.
- **CPU1** receives only the copied B275 16-pad drum snapshot and produces exactly 64 mono `int32` raw drum-bus samples. It no longer computes the remote FM voices.
- CPU0 publishes the drum job, renders all seven FM/Bass voice blocks while CPU1 works, and joins the mailbox. Authenticated DONE permits B275 drum-state commit and B275 scratch-bus mixing; a quiescent fallback keeps the original CPU0 serial drum mixer. FATAL still goes to the protected audio fault.
- CPU1's input/output digests now cover the **B275 drum snapshot, resulting state and 256-byte bus**, rather than copying three FM voices. No change to output sample format, project or sample storage, rhythmic timing or DSP parameters.
- The actual assembler-owned `b251_batch` storage in `b251_entry.S` is rebuilt from **2696 bytes to 256 bytes**; it is not enough merely to change the header typedef. The CPU1 stack remains 3072 bytes, mailbox and hold protocol unchanged.
- The strict 24,000-tick job and 120,000-tick half cutoffs, B254 raw flash interlock, B283 first-retirement diagnostic, core hold checks and watchdog behaviour remain unchanged.

**Pre-link memory prediction (not yet native result):** B275 3428 free + (2696 - 256) recovered = **5868 bytes free**, or **2796 bytes above the 3072-byte reserve**. Any compiler/link-layout changes must be measured from actual ELF, not assumed.

## Concrete build

The B288 runner reproduces the exact SHA-pinned B254 FM846 base source, applies the previously passing B275 detached drum integration **with B283 R1 diagnostic source**, applies the B288 drum-only source transform, and runs the B275 host drum output/state equivalence. It recompiles the original B251 assembler entry with the smaller batch, recompiles main and transport, links a JieLi pi32v2 ELF under the same guarded B252 linker script, and checks actual `_bss_end`, worker stack, batch symbol, linked code and SRAM reserve. Also checks the B265 R1 diagnostic overlay **host syntax only**.

The **B265 auto-core and B271 resonant-filter overlays are NOT rebased or linked in B288**, even if the source/ELF review says PASS. No installable firmware and no physical-speed claim. A subsequent rebase must rederive hook addresses from **B288 linked disassembly**; B285 hook addresses cannot be blindly reused.

The existing drum-math host test is strong parity evidence but does **not** independently prove that the new render adapter's CPU0 local-FM path is bit exact or meets the physical deadline. A separate emulator serial vs B288 CPU1 comparison, including dense project/idle tests, and physical timing measurement are mandatory before any performance conclusions.

## Run on the Mac

From a clean working tree:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b288-cpu0-fm-cpu1-drums-native-review
    python3 -m unittest discover -s tests -p 'test_beta288*.py' -q
    python3 scripts/beta288_cpu0_fm_cpu1_drum_only_native_review.py

If a local B288 branch already exists, use `git switch feature/b288-cpu0-fm-cpu1-drums-native-review` and then `git pull --ff-only origin feature/b288-cpu0-fm-cpu1-drums-native-review`. Inspect unexpected Git changes before switching.

The runner requires the existing pinned B254 review ZIP at `scripts/b275/B254_FM846_STORAGE_RECOVERY_REVIEW_ONLY.zip`, exact B242 native source/include folder, JieLi Docker compiler and previous cached toolchain. For a faster source/host-only check, add `--source-only` to the runner; it does **not** link the target.

Target output (PASS **or STOP**) is printed after `UPLOAD:`:

    B288_CPU0_FM_CPU1_DRUM_ONLY_NATIVE_REVIEW_ONLY.zip

Upload that review ZIP even if any gate fails. The output may contain source, ELF, disassembly and receipts but **must not contain an .fwsc**. Never unpack output source directly onto the original repo worktree.

## Priorities after B288

1. Audit linked B288 source/ELF and true SRAM budget, critical transport and flash pointers. STOP on changed DSP or an unverified fallback.
2. Fix and replay **B286 R2** test-only emulator C declaration order, then assess the diagnostic/digest result. No B286 physical claim.
3. Build a B288-vs-FM855 *emulator* audio/voice/drum-state parity and controlled CPU1 worker/ACK/fault comparison with matched 4/16 drums and silent STOP/idle jobs; synthesizer and Bass must remain fully functional.
4. Native rebase FM851 automatic core and FM854 fast resonant filter using **new B288 address pins** and existing flash-bank/rollback guards; do not change Companion project compatibility.
5. Only after review of RAM, CPU0/CPU1 measured deadlines and SAVE/reset safety, propose a new hash-pinned hardware image for separate owner approval. Previous approval applied solely to FM855 B277.

A physical SAVE-reset after extra layers reinforces the importance of separately diagnosing load-dependent CPU1 retirement and the SAVE/audio/watchdog path. Don't equate correlation with cause, and don't stress-test valuable unbacked songs.

## B288 R0 owner ZIP failure and R1 patch (18 December 2026)

Owner-uploaded R0 archive `B288_CPU0_FM_CPU1_DRUM_ONLY_NATIVE_REVIEW_ONLY.zip`, SHA-256 `7cc07953f606d428d44b99f1bc24d5ddfbd61ba0521319bfd13e83e8e0bf100c`, opens with valid ZIP CRC and one STOP receipt. **It is a STOP, not a native-link PASS**. The B275 independent drum renderer host regression passed `1280000 output samples / 20000 randomized blocks / 2858 quiet fallbacks`, with no state mismatch. R0 host syntax compilation of `b265_live_b283.c` then failed before target linkage because the source transform left `b275_input_digest` and `b275_output_digest` declarations inside `#ifdef B275_REVIEW_DRUM` while its new inline `b250_input/output` used them even in the unguarded diagnostic overlay. The R0 ZIP has no `B288_DRUM_ONLY_FULL_NATIVE_REVIEW_ONLY.elf` and **no measured new BSS/free-RAM result**.

R1 fixes exactly that declaration visibility. It also removes a redundant hashing pass: `b275_output_digest(2166136261u)` already includes the input snapshot plus 256-byte output bus; both cores use the same digest definition.

**Important ordering correction:** B251's existing 24,000-tick per-job deadline starts at CPU0 submit, before rendering. R0 rendered all seven FM/Bass voices locally before invoking `join`, which could falsely classify an otherwise completed CPU1 job as expired due to CPU0's own rendering time. R1 preserves the timeout policy and calls `join` after **one** CPU0 voice, then finishes the remaining six voice blocks, retaining 16-pad detached serial fallback and B283 first-digest-failure latching. This intentionally limits overlap; true full-CPU0-FM/CPU1-drum overlap requires **separately verified worker-completion timing evidence** rather than accepting stale ACKs or relaxing the 1ms deadline. Performance remains unknown until target timing measurement.

R1 additionally compiles and runs a **five-case actual generated-header host handoff test** before the native link: authenticated DONE, already-quiescent worker, zero-job submit, corrupted output digest with safe retirement, and FATAL. It checks every FM/Bass block is rendered locally on nonfatal paths and that the CPU1 join occurs before the last six voice blocks. It does not simulate a true parallel CPU1 or the physical 1ms deadline. The original 1.28-million-frame drum-math test remains mandatory.

**Run R1 on the existing B288 development branch** (not a new branch):

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git switch feature/b288-cpu0-fm-cpu1-drums-native-review
    git pull --ff-only origin feature/b288-cpu0-fm-cpu1-drums-native-review
    python3 -m unittest discover -s tests -p 'test_beta288*.py' -q
    python3 scripts/beta288_cpu0_fm_cpu1_drum_only_native_review.py

If the branch is not yet local, `git fetch origin` and `git switch --track origin/feature/b288-cpu0-fm-cpu1-drums-native-review` first. STOP on unexpected local changes. Output ZIP remains `B288_CPU0_FM_CPU1_DRUM_ONLY_NATIVE_REVIEW_ONLY.zip`; upload it even on STOP. **Do not flash anything.**
