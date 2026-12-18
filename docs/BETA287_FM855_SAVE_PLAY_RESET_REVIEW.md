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

## Owner correction: DELAYED IDLE RESET, not deterministic SAVE→PLAY (17 Dec, later report)

Owner reports **immediate PLAY after FLASH SAVED does not crash**. With the instrument left **STOPPED and IDLE** for an extended period, it may reset spontaneously, even without a further PLAY press. Earlier apparent SAVE→PLAY association must not be treated as a reproducible causal sequence; the delay and intervening idle period are material. No exact elapsed idle duration, current CPU footer, reset reason or storage validity was observed. The existing B287 receipt (owner ZIP SHA-256 870019e96d7a04bfc5163deed8a51e4e1707c85a744d429e171dc45fd3228e4b) PASSED: 14/14 read-only source guards and B265 host policy `9 musical-action / 14 retirement-corruption cases`. These validate source pathways only, and must **not** be reported as a physical fix or restart root-cause finding.

### New direct native-source findings (reopened owner's B284 linked-source ZIP)

- `bb_audio_service()` keeps servicing DMA halves while `bb_audio_started` is true, irrespective of transport running status.
- `b250_render()` submits a CPU1 job when `b250_get_link()` supplies a worker, even if its FM voices are silent. B275 also prepares a drum snapshot. An activated CPU1 can therefore receive *ongoing silent/idle jobs*.
- The B265 `b265_poll()` code **only attempts activation on a fresh PLAY or synth-note edge**, and refreshes diagnostics. No time-elapsed idle *automatic shutdown* appears in this policy. CPU1 is retired on worker safety/failure, flash or audio-stop guards, not simply because a user leaves the unit idle.
- The real `b250_audio_fault()` implementation disables ALNK audio, clears `bb_audio_started`, then spins without watchdog feeding. The firmware's `fm1_cstart()` arms the watchdog and the main normal loop normally feeds it through `service_update() → bb_recovery_usb_poll()`. A fatal worker fault could therefore present as a dark-output interval followed by watchdog reset; not uniquely proven by observation.
- The worker may be retired by timeout, mailbox integrity or output digest failure, with CPU0 serial fallback where safe. No hardware timeout or reason code has been captured on installed FM855. Source is consistent with both the heavy-project CPU1 retirement/crackle and delayed idle reset, but does not establish a shared root cause.

### Revised priority / safe physical controls

1. **Do not rely on previous SAVE→PLAY rationale.** Avoid repeated SAVE or unattended operation on valuable unbacked projects. Keep FM854 exact rollback and verified project backup.
2. **Safe nonwriting comparison only if owner chooses:** reboot while holding physical **SELECT through the splash**, which B265 `b265_prepare()` defines as disabling automatic CPU1 activation for that boot. Verify the device actually reports single-core state before interpreting. Leave transport STOPPED with a disposable/backed-up light project, with no SAVE or PLAY. Compare against normal-boot idle, avoiding repeatedly provoking a crash. If this eliminates idle reset, CPU1 lifecycle becomes more likely; if not, investigate watchdog/USB/battery/UI/flash independently. This is a diagnostic, not a fix or a guarantee.
3. Offline next stage should test worker-after-STOP sustained silent DMA jobs, bounded timeout/fallback and watchdog behaviour using **actual** B285 native image; B286 retrigger/digest tests alone do not cover this sequence. The existing B286 original STOP was a compiler declaration-order fault, corrected in R1; emulator results not yet reported.
4. Any proposed change should target an experimentally confirmed failure pathway (safe silent worker gating or controlled quiescence, with no stale in-flight jobs), not arbitrarily shutting CPU1 down, increasing timeouts or eliminating synth/drum features. Native instruction, static RAM, resume/retrigger audio parity, storage and physical timing gates remain mandatory.

**Corrected current issue title:** FM855 spontaneous delayed reset during STOP/idle, sometimes after SAVE, with a separate high-load transition to SINGLE / WORK. Source evidence does **not** show an intended automatic CPU1 idle power-off timer.

## Owner follow-up — intermittent recovery / successful idle and SAVE (18 December 2026)

After the earlier STOP/HOME/SAVE/PLAY lights-out report and one unattended reset, owner reports **leaving the unit alone again without a reset**, plus **another successful onboard SAVE**. The instrument subsequently appeared functional. The exact elapsed idle duration, CPU1 footer state, power conditions, and project persistence after reboot were not captured.

**Revised interpretation:** The failure is **intermittent**. Neither SAVE, pressing PLAY shortly after SAVE, nor elapsed idle time alone is established as a sufficient crash trigger. Do not encode a deterministic SAVE->PLAY reset or idle-timeout shutdown claim in test gates; observations are compatible with a history-dependent state/race/watchdog/power issue, but cause remains unknown. Keep the Overloaded CPU1 WORK/high-load crackling as a potentially separate bug until correlated evidence exists.

**Passive evidence to capture only if another incident occurs:** whether the performance footer was DUAL CORE/SINGLE/WORK before the incident, playing vs STOP, last musical or flash/Companion action, approximate interval since last action, whether FLASH SAVED was shown, and whether it recovered its project after reboot. Do not deliberately force repeated saves/resets on valuable material. Preserve backups and known rollback. B286 R1 review/emulator evidence remains pending. No firmware changes authorised by this report.
