# B280 — FM855 exact-candidate hardware-trial gate (17 December 2026)

**Purpose:** advance the already compiled B277 FM855 CPU1 drum-offload candidate to a reproducible, owner-reviewable physical trial without silently changing firmware. B278 R3 emulates identical output/state for serial versus CPU1-parallel paths with 4 and 16 drums (four real CPU1 calls and four joins in each parallel case). This is a functional check, not a calibrated real-time measurement.

Run the pinned, offline source and firmware/emulator evidence checks:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/fm831-gates-stretch-209
python3 scripts/beta280_fm855_hardware_trial_preflight.py
```

The runner reads scripts/b278/B277_FM855_DUAL_CORE_DRUM_PACKAGE_REVIEW_ONLY.zip (SHA-256 050dced5905c327f8aa326f94625c7f2c7a3103509dd64ccfbc57dda07bb1256) and hardware/ac791n/build/B278_FM855_CORE_DRUM_EMULATOR_EVIDENCE.zip or Downloads (SHA-256 ea8029cc85e11897419fcd151f7aee4934c561421d8d97c8fd7035f02030fc70). Supply --evidence /full/path/to/ZIP if needed. The stageaz decoder is already committed under scripts/b278.

B280 R1 correction: the B278 runner writes into `hardware/ac791n/build/B278_FM855_EMU_*/B278_FM855_CORE_DRUM_EMULATOR_EVIDENCE.zip`. B280 now automatically searches those exact B278 output folders as well as the build root and Downloads, accepting only the known R3 SHA-256. This corrects the owner's B280 STOP `missing B278 R3 emulator evidence`; it does not require rerunning the emulator or change the firmware/rollback files. Explicit `--evidence /full/path` still works for nonstandard locations.

Output: hardware/ac791n/build/B280_FM855_HARDWARE_TRIAL_PREFLIGHT_REVIEW_ONLY.zip containing the untouched trial FWSC, exact rollback, checklist, and JSON receipt. A STOP produces no firmware files. Nothing accesses the USB device, flashes, alters firmware, or declares approval.

Firmware candidate FM-1_855 SHA-256: 1967d6ceeeb04f4a0b861ee5404e76d9ff70291d60ff0d330a875422ebba800e. Exact FM854 rollback SHA-256: 6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf.

Validation: pinned ZIP SHA-256/CRC, complete UFW wrapper and eight payloads, chip and identity, protected preflash, JLFS rows and unchanged metadata, bank/cfg preservation, full app SHA-256 and two identity markers, nine rebased call sites, 3428-byte native SRAM free (3072 minimum), 148348-byte flash bank gap, four emulator cases including worker breakpoint proof and matching output/state checksums. A tampered memory-budget receipt and a false CPU1 worker trace both STOP in local negative tests.

**DO NOT FLASH BEFORE EXPLICIT OWNER APPROVAL OF THE EXACT CANDIDATE.** FM855 is a full FM846/B275 source rebuild with FM851 auto-core and FM854 fast-filter overlays rebased; it is not an FM854 binary patch. Before trial, export full project and sound-bank backups, verify FM854 rollback, record baseline CTL/OPS/MIX/TOT/LATE/FLIP on an unchanged busy project. After approval, if a flash trial is undertaken, test 4/16 drums, synth polyphony, resonant filter and delay, project save/reload, and CPU1 activity; stop and rollback on regression.

Open issues: actual 1ms worker and 5ms half-buffer scheduling, hardware stack headroom and extended musical stability; filter character resets to Legacy after reboot; post-export PLAY reset persists. No new DSP features or on-device firmware behaviour are changed in B280.
