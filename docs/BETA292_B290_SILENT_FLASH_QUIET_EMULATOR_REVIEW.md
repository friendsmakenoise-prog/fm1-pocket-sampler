# B292 — Exact B290 silent-DMA and flash-quiet lifecycle emulator gate

**18 December 2026. Source and tests staged; Mac emulator execution pending.** NO FWSC, no physical device/USB, no on-device SAVE, no flashing, no change to owner's projects or sounds.

## Accepted owner B291 integrated emulator evidence

Uploaded `B291_INTEGRATED_DRUM_ONLY_EMULATOR_EVIDENCE_REVIEW_ONLY.zip` SHA-256 `616b5f44d69ffd24a64f805ac939af9bfb6f438c9bb038bc86ae1bfef71c29c2`: ZIP CRC and 13 member uniqueness PASS. Receipt `guards_pass:true`, 9/9 emulator cases each with `returncode:0`, case PASS and independently verified raw-log hashes.

The **full B290** app SHA `3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304` was tested: 4/16 drums, serial vs CPU1, synthetic retriggers, and deliberately corrupted worker result. Four CPU1 compute/worker calls and four CPU0 snapshots per parallel case; identical serial/parallel audio, FM voice and drum state hashes. Negative case sets first-error 6 (WORK/DIGEST), safely retires CPU1, produces correct serial state/output. No unexpected fatal audio faults.

B288/B290 static SRAM still **5,876 B** free (2,804 B beyond 3,072 B reserve), no overlay additional static RAM; protected app-to-bank gap **166,820 B**. None of this proves physical deadlines, power, save/idle stability or onboard journal behaviour.

## Why B292

Owner has reported intermittent freeze/LED extinction/reboot after STOP/HOME/SAVE and later PLAY **or while unattended idle**, and also successful identical sequences. Failures were observed again after adding more layers. This is not deterministically tied to PLAY, SAVE or a physical drum pad. Loaded-project CPU1 retirement with severe crackling is potentially separate.

Actual B265/B251 source shows an activated CPU1 can continue processing *silent* DMA renders after STOP because transport STOP itself does not turn off the audio engine or enforce CPU1 retirement. The B254 protected flash guard requires cooperative retirement. A B265 `b265_flash_quiet()` helper marks the reason `B265_FLASH=2` only when retirement was clean. No idle-timeout shutdown was found in B265 source.

## What B292 actually tests

B292 reuses the exact B291 native B290 image, authentic B288 symbols, B286 R2 emulator-only injection runtime and 0.6.0 pinned emulator, and requires the owner's **byte-exact B291 PASS archive** as an input. It does not use a new firmware image.

The emulator-only test zeros seven FM/Bass test voices and deactivates all 16 drum voices, then runs **32 successive 256-frame stereo renders**, rearming the unchanged half budget each time. Each render's real B288 CPU1 transport processes four 64-frame drum jobs (128 total across the case). The emulator/test harness records loop progress in separate SRAM report words, and checks the actual B251 mailbox `seq/ack`, CPU0 buffer hashes, zero active voices, authentic `bb_fm_render` breakpoints, watchdog fatal path breakpoints and B283 first-failure latch.

Three fail-closed cases:

| Case | Meaning | Required result |
|---|---|---|
| `serial_silent_32` | CPU0-only reference (no CPU1 start) | 32 zero-audio blocks; mailbox stays seq=ack=0; no fatal |
| `cpu1_silent_32` | CPU1 stays available while rendering silent blocks | 128 authentic jobs acknowledged; same exact audio/state as serial; no fatal |
| `cpu1_silent_then_flash_quiet` | After 128 jobs, call the **actual B290 `b265_flash_quiet()`** | clean park/hold, return 1, B265_FLASH=2 before harness shutdown, no fatal, serial audio/state retained |

It traces only the test entry, CPU0 render function, actual B265 flash-quiet function and fatal audio fault to remain under the emulator's 64-event breakpoint limit (32 real render function entries/case; all 128 jobs are checked by mailbox sequence and ACK, and prior B291 tests confirmed actual worker execution on CPU1). All checks read directly from raw emulator output rather than from UI labels.

The helper captures `reason_before_audio_stop` **before** the harness invokes its final audio shutdown; it also records the reason after shutdown for analysis. That final shutdown can legitimately modify B265 reason from FLASH to AUDIO. Such a transition is a harness interaction and does **not** prove SAVE→PLAY causes the owner's reset.

**Limitations:** 32 manual DMA renders are **not** long-duration idle time, and direct `b265_flash_quiet` is **not** a full onboard SAVE journal, NOR erase/write, P33 power-cycle, automatic B265 PLAY-edge reactivation, watchdog/power-loss simulation or real-time 1ms job timing. A B292 PASS only closes a bounded silent-render/clean-core-quiet architecture gate. The user’s intermittent hardware reset remains unproven and unfixed.

## Mac commands

Use a clean worktree, inspect any unexpected local changes:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b292-integrated-silent-flash-emulator-review
    python3 -m unittest discover -s tests -p 'test_beta292*.py' -q
    python3 scripts/beta292_integrated_silent_flash_emulator_review.py --prepare-only
    python3 scripts/beta292_integrated_silent_flash_emulator_review.py

If B292 branch already exists locally, `git switch feature/b292-integrated-silent-flash-emulator-review` and `git pull --ff-only origin feature/b292-integrated-silent-flash-emulator-review` instead.

B292 automatically finds the exact B288, B290 and B291 review ZIPs from original build directories or Downloads. Missing/wrong hash is a STOP. No substitution allowed. The Mac requires the existing pinned JieLi Docker compiler and v0.6.0 emulator already used for B291.

The runner writes `B292_INTEGRATED_SILENT_FLASH_QUIET_EMULATOR_EVIDENCE_REVIEW_ONLY.zip` under a new `B286_FM855_DIAG_EMU_*` build folder. Upload it **even on STOP**; it contains receipt, source/link logs, raw per-case logs, no .fwsc.

## Next decision gate

If B292 PASS: independently review all 3 real logs and the flash-quiet before/after reason values; plan a separately isolated B265 PLAY/restart test and retained STOP/idle service test, with proper event trace and no artificial claim of hardware timing. Only then consider a separate, full native flash-package audit and new owner-approved experimental firmware build with exact FM854 rollback and complete project/bank backups. A passing emulator cannot bypass physical SAVE/reset and audio overload acceptance.

If B292 STOP: keep FM855 unchanged, identify whether the cause is the helper's assumptions, actual B251 mailbox/quiet logic or the B265 reason transition; fix exact source/test integration before moving to firmware.

## B292 R1 — initial Mac Python syntax STOP

The owner's initial Mac checkout reached `python3 -m unittest discover -s tests -p 'test_beta292*.py' -q` but failed on import: `SyntaxError: invalid syntax`, `scripts/beta292_integrated_silent_flash_emulator_review.py` line 53. The fixture search had a multiline Python `if p.is_file() and not p.is_symlink() and` with no enclosing parentheses. `--prepare-only` and full runner also stopped at the parser; **zero emulator cases executed**. This is a source-authoring error in B292's review runner, not evidence of a firmware failure.

R1 commit `804d6fbf5d65b9da2818bef8430931debe151e27` wraps the ZIP-search predicate in parentheses. Independent source inspection also checked exact B291 evidence hash, stage aliases, test-source injection anchors and the three-case configuration. The Mac must execute `python3 -m py_compile scripts/beta292_integrated_silent_flash_emulator_review.py` and the tests before trying the expensive emulator, so any further issue remains an explicit STOP. No device write/firmware change is involved.

The initial `git status --short` showed `?? scripts/b276/` (untracked fixture directory). B292 R1 does not edit, stage, clean, delete or otherwise alter that directory. Keep it intact, as other native review workflows may depend on its pinned files.

## B292 R2 — uploaded STOP ZIP: shared-generator recursion (18 December 2026)

The owner-uploaded `B292_INTEGRATED_SILENT_FLASH_QUIET_EMULATOR_EVIDENCE_REVIEW_ONLY.zip` has exact SHA-256 `2620de2034dff2cb182eb3b65fc4a3191838d263c5c204a62938f25aa476e846`. The 2-member ZIP passes CRC and contains `receipt.json` plus `python_exception.log`. Receipt reports `guards_pass:false`, `cases:[]`, `STOP B286: RecursionError: maximum recursion depth exceeded`. **No target compiler or emulator cases executed in this attempt.**

The traceback identifies B292 `source()` invoking `harness.retrigger_source()` after B292's `main()` had already replaced that shared attribute with `source` itself. This creates Python self-recursion, not a B290 CPU1/SAVE failure.

**R2 correction:** Capture `ORIGINAL_RETRIGGER_SOURCE=harness.retrigger_source` at import time *before any monkeypatch*, and call `ORIGINAL_RETRIGGER_SOURCE()` from `source()`. A new Python regression test temporarily patches `harness.retrigger_source` to the B292 handler and verifies the generated 32-block/flash-quiet C fixture is still produced without recursion; the test restores the original function afterward. No firmware, worker timing, loader geometry or test acceptance thresholds changed.

Rerun from the existing clean B292 branch:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git pull --ff-only origin feature/b292-integrated-silent-flash-emulator-review
    python3 -m py_compile scripts/beta292_integrated_silent_flash_emulator_review.py
    python3 -m unittest discover -s tests -p 'test_beta292*.py' -q
    python3 scripts/beta292_integrated_silent_flash_emulator_review.py --prepare-only
    python3 scripts/beta292_integrated_silent_flash_emulator_review.py

Use `&&` between checks if running in a single shell paste to prevent proceeding after an error. Preserve `?? scripts/b276/` as an untracked prior-work directory. Upload new review ZIP whether PASS or STOP. Do **not** flash.

## B292 R3 — owner native serial test completed; 64-event trace saturation

Uploaded B292 R2 archive **SHA-256 `63e70ff65e663a41d57ece89aedd07021c15044a516b8ec1d61c039a9c4d869d`**, 6 archive members, CRC verified. It includes compiled `overlay_disassembly.txt`, native linker symbols, raw `serial_silent_32.log` and a STOP receipt. The previous Python recursion is gone: native C source compiled and linked, and the emulator executed the first serial test. `status=STOP B286: ValueError: serial_silent_32 emulator failed`, `guards_pass=false`, 1 case in receipt, no CPU1 cases run.

The **serial report itself completed**: `phase=5`, `additional_renders=31` (32 total), `silence_confirmed=1`, `nonzero=0`, matching final audio hashes, `seq=ack=joins=0`, no first failure and no fatal audio breakpoints. The final report was captured despite the emulator subsequently idling until its step cap. The STOP came from breakpoint accounting: the exact B290 boot/runtime executed **40 `b265_flash_quiet` entries at 0x0202c9fc before entering the emulator's `b253_run` at 0x02040000**, followed by 23 of the expected 32 `bb_fm_render` entries; `FM1_BREAK_MAX=64` truncated the trace (`breakpoint_events=64`). The earlier requirement that serial cases contain *no* flash-quiet entry was also wrong: boot/runtime calls must be separated from the explicit B292 flash-quiet call. These early calls are authentic linked B290 execution, **not evidence of flash erase/write or the physical SAVE crash**.

R3 keeps the flash-quiet breakpoint **but removes the 32 render-entry breakpoints**. It traces only `b253_run`, `b265_flash_quiet`, `b250_audio_fault` and `b253_done`. The injected report counter and, in the CPU1 cases, 128 genuine mailbox sequence/ack/join values continue to enforce completion of the 32 silent audio frames. The acceptance parser divides flash-quiet calls chronologically into those **before** the test runner (must be at least one for this pinned B290 app) and those **after** test entry: zero for serial and ordinary CPU1 silent, exactly one for the explicit flash case. It requires one completed `b253_done` breakpoint and zero fatal callbacks. Any unexpected post-entry flash retirement remains a STOP. Existing job/half timer policy is unchanged.

New synthetic acceptance tests exercise all three full report shapes under 40 pre-entry flash breakpoints and assert that a missing explicit flash call, or missing test completion, fails closed. They do not substitute for the real B292 target execution. No firmware or MIDI/USB operations.

**Rerun R3 from existing B292 branch**:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git pull --ff-only origin feature/b292-integrated-silent-flash-emulator-review
    python3 -m py_compile scripts/beta292_integrated_silent_flash_emulator_review.py
    python3 -m unittest discover -s tests -p 'test_beta292*.py' -q
    python3 scripts/beta292_integrated_silent_flash_emulator_review.py --prepare-only
    python3 scripts/beta292_integrated_silent_flash_emulator_review.py

Use a shell `&&` chain if pasting all checks together. Retain the untracked `scripts/b276/` fixture folder. Upload the new B292 review ZIP on PASS **or STOP**. There is still no hardware proof of automatic activation, flash journal recovery, idle stability, power transition or physical audio budget.

## B292 R4 — owner R3 uploaded archive; infinite completion-loop breakpoint (18 December 2026)

Uploaded `B292_INTEGRATED_SILENT_FLASH_QUIET_EMULATOR_EVIDENCE_REVIEW_ONLY.zip`, **SHA-256 `5c578b7f8410f795b911ead97cf7fab9e1c12fa715affed70c6bb9ad7a6d54dc`**, six unique members, ZIP CRC PASS. Receipt says `guards_pass:false`, `cases:[serial_silent_32]`, `returncode:0`, `breakpoint_events:64`, `trace_budget_exhausted:true`, `status=STOP B286: ValueError: ...serial_silent_32 emulator failed`. The raw log SHA is `e84c3e2be50f73a51a2b62f74fb13095b702af276dc24e9ce44a71fa250e812b`; receipt matches. No CPU1 cases ran.

The completed serial SRAM report is internally consistent: `phase=5`, `silence_confirmed=1`, `additional_renders=31`, `nonzero=0`, `seq=ack=joins=0`, `first_failure=0`, `reason_before_audio_stop=0`, `reason_after_audio_stop=3`, audio hashes both `1299645893`, no fatal callback. Trace shows **40** boot-time `b265_flash_quiet` entries before the test entry, zero additional flash calls after it, and **23 repeats of `b253_done`** after normal completion, filling the 64-slot capture buffer. These `b253_done` hits are expected because the emulator-only test function deliberately loops forever while parked after setting `phase=5`; they are **not repeated app shutdown calls or crashes**. This is a *trace instrumentation failure* and cannot be credited as a 3/3 PASS.

**R4 remedy:** Remove the `b253_done` breakpoint entirely from B292 trace registration. Continue to require authentic test-entry, startup flash history, exactly the expected post-entry flash call count, zero fatal-path hits, and the final SRAM `phase=5` plus all render/voice/silence/seq/ack/join/retire fields. This retains fail-closed completion checks, with no trace event generated from the infinite parking loop. Updated synthetic tests exercise each mode, an absent explicit flash call, incomplete `phase=4`, and the absence of the spin-loop breakpoint. No native firmware/worker/timeouts changed.

Rerun B292 from the same branch after pulling latest:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git pull --ff-only origin feature/b292-integrated-silent-flash-emulator-review
    python3 -m py_compile scripts/beta292_integrated_silent_flash_emulator_review.py
    python3 -m unittest discover -s tests -p 'test_beta292*.py' -q
    python3 scripts/beta292_integrated_silent_flash_emulator_review.py --prepare-only
    python3 scripts/beta292_integrated_silent_flash_emulator_review.py

If running as one paste, chain using `&&` to stop on any failure. Keep the original `scripts/b276/` untracked fixture untouched. Upload the new B292 evidence ZIP, whether PASS or STOP; no flashing.


## Owner B292 R4 PASS — independently verified (18 December 2026)

The owner-uploaded \`B292_INTEGRATED_SILENT_FLASH_QUIET_EMULATOR_EVIDENCE_REVIEW_ONLY.zip\` has SHA-256 \`ae54285edc46ab23d3477ec7c7c9e6c3b9842720657c18ba9f7213728e3bab52\`. ZIP integrity PASS; seven unique entries, including three case logs and native build/disassembly/symbol evidence. Independently verified that each raw case log SHA-256 equals the receipt and that all three cases have \`returncode=0\`, \`case_pass=true\`, \`trace_budget_exhausted=false\`, \`phase=5\`, \`additional_renders=31\`, \`silence_confirmed=1\`, \`nonzero=0\`, and zero \`first_failure\` or unexpected \`b250_audio_fault\` hits.

- \`serial_silent_32\`: 32 silent 256-frame renders, no CPU1 job, \`seq=ack=joins=0\`, final buffer hash \`1299645893\`; 40 flash-quiet calls *before* B292 test entry, none after; 41 total breakpoint events.
- \`cpu1_silent_32\`: 32 silent renders, \`seq=ack=joins=128\`, CPU1 cleanly retired at final audio-stop, matching hash \`1299645893\` and same FM/drum-state hashes as serial; 40 startup flash-quiet calls, zero test flash calls, 41 total events.
- \`cpu1_silent_then_flash_quiet\`: same 128 acknowledged jobs and matching hashes; one additional flash-quiet call *after* B292 test entry, \`flash_quiet_result=1\`, \`reason_before_audio_stop=2\` (FLASH), \`reason_after_audio_stop=3\` (AUDIO), clean final retirement, 42 total events. Exactly the expected transition in this test harness.

**Accepted:** \`PASS B292 3/3 B290 SILENT DMA / FLASH-QUIET CPU1 LIFECYCLE - EMULATOR REVIEW ONLY\`. The R3 repeated parking-loop breakpoint issue is corrected: no trace saturation. This is an actual 3/3 emulator PASS, not a physical stability claim.

**Still not tested:** true onboard NOR erase/program/journal/recovery, natural B265 musical-edge CPU1 activation or post-FLASH restart, long-time unattended idle, voltage/power-state changes, watchdog cause, physical 1ms/5ms render deadlines and FM855 loaded-project crackle. The owner intermittently observed resets after some SAVE/PLAY/idle histories and also successful identical actions. No root cause is established; no FM855 firmware was changed. Complete Companion backup and exact rollback are still required before any new hardware experiment.
