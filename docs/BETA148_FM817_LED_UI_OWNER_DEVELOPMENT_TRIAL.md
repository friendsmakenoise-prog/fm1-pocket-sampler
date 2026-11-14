# Beta148 — FM817 first owner LED/UI development trial

**Experimental trial preparation. User directs us to prioritise development.**
**No firmware has been installed by this PR or its tooling.**

## Scope decision (14 November 2026)

The owner explicitly waived **deliberate power-cut testing**, including
unplug-during-flash and mid-transaction boot recovery demonstrations, for
this reversible experimental stage. Do not keep blocking Timer5, LED, display
and musical development on that low-probability scenario. Document it as a
known residual risk, not a condition to clear before every experimental build.

This waiver is **not** permission to bypass functional checks for faults
that could happen in ordinary operation: first boot, button/encoder scan,
audio/clock timing, crash/watchdog, normal NOR SAVE/LOAD, or routine USB
sample transfer. Do a short staged physical test and retain the working
FM816 fallback. The user accepts the risk that an interruption during a
firmware/flash operation might require recovery or, in the worst case,
more involved reprogramming.

## Evidence already completed

- Beta147 combined UI/Timer5 source-only and native JieLi link PASS.
- Full owner Mac regressions: **281/281 PASS**.
- Read-only audit regressions: **7/7 PASS**.
- Native app: **345,864 bytes** (SHA-256
  `fdfe12a7946fc50a6973408b009f26c4a9badf86cbf3d34bb02993071e6b628c`).
- Linked free static RAM: **10,928 B**; BBD1 app gap: **6,104 B**.
- .ram_text 10,308 B, .data 468 B, .bss 86,896 B.
- Timer5 interrupt at 0x01C0282C (24 B), calls `fm1_input_tick`
  at 0x01C00000 (784 B) via a RAM-to-RAM call.
- Eight shared GPIO/key helpers inlined; flash-resident
  `fm1_input_scan` remains available for boot/polling fallback.
- Existing FM793-derived `bb_irq_quiet()` disables all 128 ICFG slots
  and CPU interrupts at boot. Beta147 then attaches only Timer5 IRQ63
  via Sloop `fm1_timer5_start` and enables interrupts after start.
  No `fm1_irq_init` or `fm1_fault_c` survived the link; the separate
  Sloop fatal-fault reporter is not part of this prototype. Physical
  runtime/boot stability still must be checked.
- No unplug/power-cut fault injection is required for the first trial.

## New FM817 offline trial image preparation

`scripts/beta148_fm817_led_ui_trial_package.py` is a **packager only**.
It uses the exact byte-for-byte owner-linked Beta147 combined native app;
does **not** recompile, alter sequencer logic or sound banks, and must
not alter the working FM816 source/app on disk. It:

1. Pins both the generated C and native SHA-256 to owner evidence.
2. Reads the known FM812 authenticated firmware package and the reviewed
   FM814 static 16-pad BBD1 image (SHA-256
   `93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db`).
3. Uses the existing audited FM816 JLFS package function to carry all
   project/ABC/DX7/Bass/USB writer code and exact static BBD1 audio.
4. Changes only two native `FM-1_816` identity occurrences to
   **`FM-1_817`**, updates the two JLFS CRC fields and UFW identity,
   and checks the decrypted roundtrip.
5. Stores an immutable, SHA-addressed FM817 review image and JSON report
   in the Git-ignored `hardware/ac791n/build/beta148_fm817_led_ui_trial`.
6. **Never** accesses USB, MIDI, NOR, M-UPGRADE or the device.

The new firmware identity avoids the updater's same-version collision.
The candidate is **not automatically flash approved** just because the
packager exits 0.

### Next Mac commands (offline)

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm817-b148-led-ui-owner-trial

python3 -m unittest discover -s tests/beta124 -p 'test_beta148_fm817_led_ui_trial_package.py' -q && \
python3 scripts/beta148_fm817_led_ui_trial_package.py
```

If already on the branch, use `git switch feature/fm817-b148-led-ui-owner-trial`
then `git pull --ff-only origin feature/fm817-b148-led-ui-owner-trial`.
If `git status` reveals uncommitted changes, preserve them rather than
force-switch. If the old FM814 reviewed package is missing, pass its
verified local file as `--fm814 "/absolute/path/to/file.fwsc"`. Do not
fetch arbitrary third-party firmware for this purpose.

Send the PASS/STOP output and SHA-256 of the created candidate. This
step does **not** launch an updater or modify the hardware.

## First owner-operated physical trial — only after reviewing candidate

Before any actual FM817 manual update, keep a copy of the exact **working
FM816 rollback FWSC**, the known-good `.bboyproj` file and pad/ABC/DX7
backups on the Mac. If the package cannot be matched to working rollback,
stop the physical update (no extra power-cut test is requested).

For the first physical A/B, use a disposable or empty song:

1. Power-on, HOME/OCT-DOWN recovery gesture, and a clean return to HOME.
2. Visit all pages for LED behaviour (especially outside the sequencer),
   hold pads, turn encoders, watch for strobing and stuck LEDs.
3. Play multiple drum voices and a synth/Bass phrase while navigating pages;
   monitor dropouts or stuck notes.
4. Stop/restart playback and verify button edge response over several minutes.
5. Once basic runtime behavior is stable, try a *copied* noncritical song
   and conventional SAVE/LOAD. Do not deliberately cut power during saves.
6. On any unexpected boot, audio, UI or project issue, stop the trial and
   return to the owner-verified FM816 image.

## Existing musical bugs still on development list

The Beta147-derived code **does not yet** fix the sequencer's invalid
BAR-shrink-and-DOUBLE drum event state reported in Beta144. A successful
flash can still give FLASH SAVED followed by LOAD FAILED for corrupted
musical event order; don't treat this as a Timer5 regression and don't
use a unique song for early testing. Follow-up needs K1 4→2 BAR event
normalisation, DOUBLE bounds, pre-SAVE musical-state validation,
and long sample tails crossing bar boundaries.

**Development priority:** get first physical LED/display results, then
fix the confirmed BAR/DOUBLE save-validity bug and sample-tail overlap
before expanding resampling/time-stretch/FX.

**Explicitly deferred:** deliberate flash interruption / power-cut
recovery stress testing. **Not deferred:** normal boot, audio, keys,
LED stability, ordinary project SAVE/LOAD, and successful rollback.
