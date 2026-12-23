# B313 — consolidated native TIMER and nine-case emulator pre-hardware gate

**Date:** 23 December 2026  
**Branch:** `feature/b313-native-profiler-pretrial`  
**Current physical firmware:** **FM857 remains installed.**  
**Companion:** Web **0.3.35**, FM857 Sample C restore confirmed physically by owner.  
**Status:** **native/emulator review candidate only; never a flashable firmware.**

## Objective

Close every credible **offline** question about the CPU0/CPU1 scheduling prototype before preparing a separate, explicitly approved, rollback-protected physical timing trial. Preserve all six FM synth voices, Bass, all sixteen drums, every filter character and unchanged project/storage/USB protocol. The owner reports severe distortion when the newly restored Sample C is played with the loaded project. This may be **audio amplitude clipping, missed audio DMA deadlines, or both**. No evidence yet proves which.

## Source provenance and ABI

B313 is based on the exact SHA-verified **B307 2-voice FM/detached drum native review**, **B312 20-byte ABI-safe fail-closed renderer**, **B308 18/18 emulator baseline**, and **B288 original transport source**. The B288 transport is pinned to its exact accepted archive, and its `transport.o` must byte-match B307's transport object before any patching.

Unlike B311, which grew the link struct to 28 bytes while the native object owned only 20, B313 keeps the actual five-field `b250_link` structure **unchanged**. The source rewrite changes only the optional first-voice TIMER begin/end calls on CPU0; it leaves the original join, digest, retirement and fault paths intact.

B313 adds target-local, read-only `b312_probe_pending()` in a **recompiled transport object**, not as an extra field in the 20-byte link. It samples CPU1's sequence/inverse, ACK, fault and enabled/inflight state and checks for snapshot changes. **Next-voice WCET=0 and join reserve=0**, so it **cannot permit a second pre-join voice**. The native experiment intentionally follows the conservative one-voice overlap path until a measured bound exists.

The CPU0-only `TIMER` peak/last/count variables are diagnostic scalars. There is **no device display or USB readout of these variables yet**. They can be verified by the native symbol/emulator; presenting them as user-observable hardware data before a diagnostic readout would be inaccurate. Timer sampling itself adds overhead, so comparisons must retain this qualification.

## Full Mac pretrial

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b313-native-profiler-pretrial 2>/dev/null || \
git switch --track origin/feature/b313-native-profiler-pretrial
git pull --ff-only origin feature/b313-native-profiler-pretrial

python3 -m py_compile scripts/beta313_native_timer_pretrial_review.py &&
python3 -m unittest discover -s tests -p 'test_beta313*.py' -q &&
python3 scripts/beta313_native_timer_pretrial_review.py
```

The runner requires pinned B288/B307/B308/B312 archives. If a prerequisite isn't found, it **STOPs** and still produces the review ZIP, rather than guessing or silently substituting another source. The `--b288-zip`, `--b307-zip`, `--b308-zip` and `--b312-zip` options accept absolute paths, and the expected output is:

`B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip`

The runner compiles the modified 57-case C handoff fixture with undefined-behaviour sanitisation; **recompiles main AND transport** with the original JieLi toolchain; links the complete development ELF; audits the original 20-byte link, CPU1 stack/batch/mailbox, free SRAM margin and original nine native hook sites; **rebases** the original auto-core and resonant filter overlays; validates bank separation; and attempts the actual dual-core nine-case emulator comparison against B308's accepted B307 audio/voice/drum/gain/nonzero hashes.

Only a `guards_pass=true` receipt after all of those stages qualifies for **B313 offline acceptance**. It still does not validate physical TIMER frequency, worst-case timing, CRC of a flashable wrapper or audio on the device. The runner deliberately generates **no `.fwsc`**.

## Already established independently before B313

| Stage | Proven evidence | What it cannot prove |
| --- | --- | --- |
| B307 | Native source, real ELF, 20-byte transport link, nine auto/filter hooks, 16 detached drums | Reduced crackling on FM857 |
| B308–B310 | B301/B307 18/18 emulator tests and 17 CPU1 ACK-vs-CPU0 join pairs | Emulator steps = physical TIMER |
| B311 | 57/57 host C cases; 16 synthetic budget scenarios, 6 approve extra voice | Native-safe ABI; calibrated WCET |
| B312 | Corrected 20-byte ABI, 57/57 C cases and 16/16 synthetic decisions | Working native read-only probe |
| B313 | Native/rebuilt-transport/9-case parity **pending full Mac receipt** | Actual FM-1 safe hardware deadline |

## Physical trial checklist (AFTER offline acceptance)

- Preserve two verified complete-project backups, a copy of the existing **FM857** firmware, and the separate exact **FM854** rollback image. Confirm exact SHA for both prospective/rollback firmware and independent flash region protection before using any device updater.
- Keep mixer gain, selected filter and same project's sequencer/pad patterns reproducible across comparisons. If Sample C is already clipping, repeat a **low-gain** run without removing musical voices, drums or filter capabilities: log `TOT`, `FMUS`, `LATE`, `FLIP`, and audible clipping/glitches for Sample C muted/unmuted and original/reduced levels. Distinguish signal peaks from missed DMA timing.
- No user should flash a development `.elf`, `.bin` or `REVIEW_ONLY` archive. A future separately prepared candidate must pass independent FWSC identity, CRC, protected sound bank, journal, complete-project and hardware rollback gates.
- The first timing trial should observe behavior with **adaptive overlap disabled** (WCET=0). Do not enable two-voice scheduling until real hardware gives an independently defensible upper bound including probe, IRQ and join overhead.
- Companion's running server is already bound to `http://localhost:8765/`. Switching Git branches **does not require restarting it**; refresh the page to load Web 0.3.35 and confirm the footer.

## Stop conditions

If compile, ELF symbols, SRAM/stack, nine-call mapping, overlay rebase, emulator parity, import source hashes or source/synthetic tests fail, **STOP and fix source**. No trial firmware approval. If previous sample transfer had failed after a bank-write BEGIN, inspect recovery before retrying; owner has now confirmed Sample C restore completed successfully.

The roadmap after **B313 offline PASS** is a *separate B314 controlled diagnostic hardware packaging and physical trial*, subject to explicit approval of exact SHA and verified rollback. No firmware flash is planned by B313.
