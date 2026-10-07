# v0.9.3-r1 — Hardware Beta 2.1: Release De-click

## Real-hardware finding

Beta 2 (`FM-1_820`) successfully produced the first native B-Boy six-operator FM voice on real FM-1 hardware. The voice rendered at roughly 367 us peak for a 256-frame half against an approximately 5805 us deadline.

Release testing exposed a short, pitch-dependent double click immediately when a key was released. Short presses produced the loudest click; low notes made it much less obvious.

## Root cause and fix

Source review showed the Beta 2 note-off path already preserved operator phase and current envelope level: note-off only moves active operators into `BB_EG_RELEASE`. There is no phase reset or envelope reset at release.

The foreground audio proof did, however, immediately redraw the live LCD when the physical key state changed. The SLOOP LCD driver uses polled DMA and `lcd_sync()` waits for the active display transfer. That blocking wait can starve the foreground audio half-buffer exactly at note-off, producing an audible discontinuity whose character follows the current waveform/pitch.

Beta 2.1 therefore:

- identifies as `FM-1_821`;
- leaves the six-op FM render, phase progression and envelope math unchanged;
- adds `bb_fm_voice_active()` to detect attack/decay/sustain/release activity;
- defers all live diagnostic LCD redraws while any operator envelope is active;
- flushes one pending live redraw only after all six operators reach `OFF`;
- retains `FMUS`, MASTER control, key mapping and all recovery paths;
- adds a build gate for the LCD/audio guard.

## Test target

After flashing, repeat the exact Beta 2 release test: middle key with short and long presses, then lowest/highest keys. The expected result is the same short envelope tail without the immediate double pop.

This remains a monophonic fixed-patch six-op hardware/CPU proof, not yet the exact msfa/DX7 engine.
