# B286 — B285 FM855 diagnostic image: emulator-only pad/retrigger evidence

**Date:** 17 December 2026. **Status:** review only, no firmware, flash or device access.

## Source & image provenance

B284 owner native ZIP SHA256: `d9c969f871c5f5961bd5d608a5eced28c8b9e41b03bca3db0ee0ba774a0ba858`
B284 linked ELF SHA256: `e4fa405da38b7e8447115885cdd97fccc9526c3902c9026ab0a91129b82a3b40`
B285 owner native ZIP SHA256: `6b7441ad14192aee239932a795524a4ca3a43d2967a2c5c19964a21ce85b48f2`
B285 rebased application SHA256: `758bba7c20d2eae78bd98befef2d26ee563e44204128fd6b4276abd1774d5ddc`.

B285 upload validated: ZIP CRC, 39 unique members, 9 exact original call-site replacements, 2684-byte B265 auto-core overlay and 228-byte B271 filter overlay, both matched against independently checked ELF .text sections. All added sections are appended; no unexpected change to the original parent base. Application 203964 B, bank gap 148004 B, B284 BSS end 0x01c1f29c, static free RAM 3428 B (reserve 3072 B). Host drum and filter equivalence logs PASS. This supports **native integration**, not physical worker timing or reliability.

## B286 objective

Reuse the original B278 source-pinned emulator-only B253 lifecycle harness and the verified v0.6.0 simulator, but replace its exact prior FM855 B277 application with the **B285 review-only composite** at the actual XIP address. Rebase symbols from the **B284 ELF**; ensure the boot-normal-loop hook is now 0x0201d05c rather than the B278/B275 address. The emulator-only hook lives at 0x02040000 and is never written into an installable .fwsc.

Run nine scenarios:
1. 4 active drums serial baseline.
2. 4 active drums CPU1 parallel.
3. 16 active drums serial baseline.
4. 16 active drums CPU1 parallel.
5. 4 active drums with **synthetic pending/retrigger state** serial.
6. Same 4-drum retrigger state CPU1 parallel.
7. 16 active drums with synthetic pending/retrigger state serial.
8. Same 16-drum retrigger state CPU1 parallel.
9. 4-drum parallel worker with first join digest deliberately corrupted; require CPU0 fallback, matching serial output and first retirement diagnostic reason **6 (WORK/DIGEST)**.

For parity cases require matching 256-frame audio, FM voice state, all 16 drum states, velocity/gain state and nonzero output count. For CPU1 cases require four actual worker/compute hits on CPU1, four CPU0 snapshots and four valid joins, no overflowed trace, audio fault or first-error latch. For digest fault require actual `b283_note_digest` hit on CPU0, fail-first reason 6, safe retirement and matching serial audio/state.

**A synthetic pending drum voice is not a physical drum-key press.** It exercises the real drum-rendering/retrigger source but not the physical input scanner, flash access path, DMA timing, voltage or scheduling. Neither successful emulator jobs nor the recorded 5000ms emulator logs can prove a 1ms worker deadline, 5ms half deadline or absence of hardware glitches. Host/editor tests and this emulator must not be represented as owner-approved firmware.

## Run on Mac (from a clean working tree)

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b286-fm855-diagnostic-emulator-gate
    python3 -m unittest discover -s tests -p 'test_beta286*.py' -q
    python3 scripts/beta286_fm855_diagnostic_emulator_review.py --prepare-only
    python3 scripts/beta286_fm855_diagnostic_emulator_review.py

If the branch already exists, use `git switch feature/b286-fm855-diagnostic-emulator-gate` and `git pull --ff-only origin feature/b286-fm855-diagnostic-emulator-gate`. Do not discard local changes. B286 automatically finds the exact hash-matching B284 and B285 archives in their prior build folders or Downloads. If the exact file is absent, **STOP**, do not substitute another build. Host JieLi Docker toolchain, cached or pinned emulator and B253 source dependencies still required.

The runner always writes a read-only review ZIP into a newly created folder in `hardware/ac791n/build`. File name:

    B286_FM855_PAD_RETIREMENT_EMULATOR_EVIDENCE_REVIEW_ONLY.zip

If it fails, upload the STOP ZIP; the receipt, compiler log and per-scenario raw logs explain which gate failed. Do not flash or install anything from B286.

## Decision gate

After emulator PASS, independent audit of raw logs and checksums is required. Then any proposed physical diagnostic still needs byte-pinned package review, exact FM854 rollback, project/sound recovery check, flash geometry verification and explicit approval for that exact new firmware. This step does **not** select the B282 processor allocation. If retrigger parity fails, fix that first; if digest-fault retirement fails, do not proceed to hardware.

The existing FM855 hardware regression is: owner restored Overloaded project, it started in DUAL CORE, then a physical drum-pad press coincided with SINGLE / WORK and strong crackling; screenshot TOT6461, LATE232, FLIP274. Emulation cannot on its own identify that exact physical trigger path.

## R1 — uploaded STOP evidence and source-only compiler correction

Owner-uploaded B286 ZIP SHA-256 `7f56d085fdec87317ab985dfc7fe46afd0bbf85a367a150568ead7749b9565eb` is a valid ZIP with 3 members (receipt.json, native_build.log, python_exception.log). It reports `fixture_guards_pass:true`, `guards_pass:false`, zero emulator cases executed. The actual JieLi compiler STOP is `use of undeclared identifier 'b253_case'` at lines inside `b278_set_drums()`, caused by injecting synthetic retrigger-selection conditions into a helper defined before the later test-only `b253_case` definition. This is **harness C declaration order**, NOT evidence of DSP parity, worker timing, flash or hardware failure. R1 adds a type-matched forward declaration before the helper and tests its ordering; no native firmware, target production image or safety timers modified. Rerun the B286 unit tests and emulator runner and upload any PASS/STOP ZIP.

## Owner hardware correction — SAVE then PLAY reboot

Actual owner's reproducible standalone sequence (FM855, new/light project): transport **STOP**, navigate to **HOME**, press **SAVE**, wait for `FLASH SAVED`, interface remains responsive to menu scrolling, then press **PLAY**; lights extinguish and unit resets. This means SAVE commit appears to complete and the failure occurs on the subsequent PLAY edge; durable flash contents are not independently verified by the UI indication. **Companion need not be connected.** Do not label it a transfer crash. Treat separately from the older post-export PLAY defect until proven identical.

B265 source specifically allows a PLAY-edge attempt to relaunch CPU1 after a clean `B265_FLASH` retirement. Its launch path calls `bb_audio_stop`, verifies power and mailbox retirement, and can call `b250_audio_fault` if `b251_start_review` fails. This is a strong **source-consistent candidate** but a STOP/HOME/SAVE/PLAY hardware trace is needed to attribute the actual reset to that path instead of the ordinary PLAY/audio service. Do not repeat SAVE cycles on an unbacked project, bypass interlocks or relax timing limits. Perform a separate read-only SAVE->PLAY transition audit before another proposed hardware image.
