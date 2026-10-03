# v0.3.1 — Manual Chop Workflow + Track Level

- Marks v0.3.0 as the **Playable Groovebox Checkpoint** milestone.
- Reworks MAN chop capture around the physical key order:
  - S01 is fixed to MASTER START and starts the audition pass if required.
  - S02..S24 stamp successive shared chop boundaries while audio plays.
  - out-of-order keys are ignored and the UI reports the expected next key.
- Adds manual-chop undo:
  - SEL while MAN+REC is armed removes the most recent boundary.
  - desktop Backspace performs the same undo.
- Adds per-Sample A/B/C **track level** on MASTER TRIM K4 (0–200%).
- Track level applies to chop playback, sequencer playback and master audition.
- Existing per-chop K4 LEVEL remains available in CHOP EDIT and multiplies with track level.
- LINK CHOPS remains ON by default.
- Sequencer behaviour from v0.3.0 is intentionally unchanged.
