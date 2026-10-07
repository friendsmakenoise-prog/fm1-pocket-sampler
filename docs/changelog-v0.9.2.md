# v0.9.2 — Hardware Beta 1: Native Audio Bring-Up

## Hardware milestone

- Promotes the real-device target from recovery-only Beta 0.1 to the first native audio proof.
- Retains the already-tested application USB recovery path and official V15 rollback model.
- New package identity: `FM-1_810`.
- Adds native ALNK0/I2S + external-codec initialisation derived from the pinned GPL SLOOP HAL.
- Adds a deliberately small foreground-polled 256-frame stereo double buffer rather than the eventual production IRQ scheduler.
- Adds a low-level triangle test tone across all 27 physical keys, F3..G5.
- If several keys are held, the lowest held key drives the bring-up tone.
- Reads the physical MASTER ADC and scales output in software; output starts silent until a valid MASTER reading is available.
- Audio is stopped before application recovery or OTA handoff.
- FM synthesis, sampler playback, sequencer, effects, UAC/USB audio and normal project/sample/preset flash writes remain intentionally absent.

## Beta 0.1 acceptance now proven on hardware

- B-Boy custom boot succeeded.
- M-UPGRADE detected `FM-1_801`.
- Normal and OCT- boot recovery both worked.
- OCT-/OCT+ 3-second running recovery worked.
- Official V15 restored successfully from B-Boy recovery and booted factory-fresh.
- All 27 physical keys, every front-panel button and all seven rotary encoders were validated.
- Battery-only boot and USB hot-plug were validated.

## Safety / package invariants

- Reuses the reviewed Beta 0.1 V15 repacker.
- Stock UBOOT/config, VM, BTIF, USR, key_mac and official `ota.bin` remain protected.
- Direct application flash writes remain restricted to OTA staging `0xE0000..0xE5000`.
- Mask-ROM `usb_update_mode` remains forbidden from the linked app.
- Beta 1 adds explicit link-time gates for the native-audio bring-up functions and audio marker strings.
