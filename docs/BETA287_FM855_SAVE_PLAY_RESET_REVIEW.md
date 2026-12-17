# B287 — FM855 STOP/HOME/SAVE/PLAY reset: read-only lifecycle audit

**Observed physical sequence, 17 December 2026:** New/light project, transport STOP, HOME, SAVE produces **FLASH SAVED**; FM-1 remains responsive to navigation and menu operations; the **subsequent PLAY press** extinguishes LEDs and the device resets. Occurs using physical controls, not requiring a Companion transfer. The display's FLASH SAVED message is evidence of completing the intended journal result path, but not independent verification of post-reboot persistence.

**Separate observation:** On the Overloaded project while playing, a drum-pad press coincided with DUAL CORE -> SINGLE / WORK and severe distortion; on a new/light project physical pad presses have not triggered the same state change. Physical pad input alone is not a B265 auto-core activation event: b265_action fires on PLAY or fresh synth-note input. Do **not** infer the new project's CPU1 was running merely because drums played normally.

## Source-confirmed candidate lifecycle

1. B254 raw-NOR flash wrappers require b251_quiet (cooperative CPU1 stop plus held confirmation); exact B276 source rebase replaces the relevant original b251_quiet call with B265 b265_flash_quiet. The full onboard save path and its precise raw-NOR transactions still need independent tracing.
2. When CPU1 was enabled, b265_flash_quiet records B265_FLASH only if the retirement is clean; otherwise WORK. If CPU1 was not enabled, no reason is set by that path.
3. B265_poll permits subsequent new PLAY/first synth-note activation when attempted==0, **or after** REASON==B265_FLASH; it requires no active writer and quiet_music.
4. B265_launch on restart verifies clean hold/retirement and saved core power state, then stops audio in LAUNCHING state, rechecks power, and calls b251_start_review; a failed start can call b250_audio_fault. A source-consistent cause of dark LEDs/reset is therefore a **post-SAVE CPU1 relaunch failure**, not a proven cause.
5. A normal PLAY pathway could also fault independently of SAVE (and this project already records an older post-export PLAY reset). Source-only inspection cannot identify a watchdog, crash address, or real hardware timing.

**Disambiguating controlled comparison after verified backups and a safe diagnostic image:** fresh boot -> STOP/HOME/PLAY (without SAVE) versus fresh boot -> STOP/HOME/SAVE/FLASH SAVED/PLAY. Capture CPU footer before SAVE and before PLAY; record whether CPU1 was initially enabled, the precise display after SAVE, and whether stored project is recalled after reboot. Do not repeatedly reproduce the crashing write path on valuable work. No such additional hardware test was run during B287.

## Uploaded B286 evidence

B286 original STOP archive SHA256 `7f56d085fdec87317ab985dfc7fe46afd0bbf85a367a150568ead7749b9565eb` passed ZIP CRC and source/image preflight, but contains **0 emulator cases**. Source-only C compiler failed on the synthetic drum fixture because the helper accessed `b253_case` before its definition, yielding four undeclared-identifier errors. B286 R1 corrects the declaration order, adds an ordering test, and preserves existing B285 image and safeguards. No hardware or DSP regression demonstrated by the B286 STOP.

## B287 runner scope

The B287 runner inspects actual B265 policy, B251 transport, B254 flash guard and B276 exact rebase hooks. It runs the original host C B265 action/retirement policy test and writes a ZIP containing an independent source audit and suggested control matrix. The analysis is **read-only**: no firmware, native target binary, flash, MIDI, USB or device write.

Run from a clean worktree on the branch:

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b287-save-play-lifecycle-review
    python3 -m unittest discover -s tests -p 'test_beta287*.py' -q
    python3 scripts/beta287_save_play_lifecycle_audit.py

If the branch is already local, switch to it and run git pull --ff-only origin feature/b287-save-play-lifecycle-review. Stop if unexpected local changes exist. ZIP: B287_SAVE_PLAY_LIFECYCLE_AUDIT_REVIEW_ONLY.zip, upload even on STOP.

Also on this branch is the B286 R1 emulator fixture correction; it remains review-only and can be rerun independently:

    python3 -m unittest discover -s tests -p 'test_beta286*.py' -q
    python3 scripts/beta286_fm855_diagnostic_emulator_review.py

The eventual fix should not disable B254 flash safety, relax 1ms/5ms budgets, or remove features. A diagnostic image must be validated for app/ram/rollback geometry, emulator transport and lifecycle before proposing a separate exact-hash hardware flash, subject to explicit owner approval.

**Acceptance:** B287 source audit pass proves only that these possible control edges exist and are unchanged; it is neither an actual physical repro nor a patch for the reset. Consider SOURCE PASS and FIRMWARE FIX as separate milestones.
