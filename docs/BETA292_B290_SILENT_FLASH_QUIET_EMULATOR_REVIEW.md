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
