# v0.9.3 — Hardware Beta 2: First Native 6-Op FM Voice

## Hardware milestone

- Builds directly on the hardware-proven Beta 1 audio path and the Beta 0.1 recovery shell.
- New package identity: `FM-1_820`.
- Replaces the triangle bring-up tone with the first actual B-Boy synth voice.
- Adds one native **six-operator sine-FM voice** using two parallel three-operator stacks; all six operators are active.
- Adds fixed operator ratios and four-stage per-operator amplitude envelopes.
- Adds last-note-priority monophonic playing across the full 27-key F3..G5 keybed.
- Keeps physical MASTER as software output level and starts silent until a valid ADC reading is available.
- Adds on-device `FMUS` instrumentation: peak microseconds spent rendering one 256-frame audio half. The foreground half-buffer deadline is about 5805 us at 44.1 kHz.
- Audio/FM state is stopped before application recovery or OTA handoff.
- Normal and boot-time application USB recovery remain unchanged.

## Scope boundary

Beta 2 is intentionally a **fixed-patch CPU/audio proof**, not yet the final DX7-compatible engine. It does **not** yet implement the exact msfa/Dexed parameter model, 32 DX7 algorithms, operator feedback, pitch EG, LFO, VCED/VMEM patch loading, Yamaha SysEx or polyphony. Those are staged after real-hardware render timing is measured.

## Beta 1 acceptance now proven on hardware

- `FM-1_810` flashed through official M-UPGRADE and booted as `AUDIO READY`.
- B-Boy-generated native audio was audible from the FM-1 hardware output.
- Pitch mapping rose correctly across the physical keybed.
- MASTER level control was smooth with useful range.
- Rapid note-on/note-off/retrigger testing behaved correctly.
- Holding a note while entering OCT-/OCT+ recovery stopped audio cleanly before the recovery screen.
- M-UPGRADE still detected the unit correctly in recovery.
- Normal reboot after recovery retained working audio.
- OCT- held at power-on still entered application USB recovery.

## Safety / package invariants

- Reuses the reviewed Beta 0.1 V15 repacker.
- Stock UBOOT/config, VM, BTIF, USR, key_mac and official `ota.bin` remain protected.
- Direct application flash writes remain restricted to OTA staging `0xE0000..0xE5000`.
- Mask-ROM `usb_update_mode` remains forbidden from the linked application.
- Beta 2 adds link-time gates for the six-op render, note-on/off path, native audio path and FM marker strings.
