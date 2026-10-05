# v0.7.0 — Sequencer Tools & Undo

Workflow-focused sequencer release on top of v0.6.3.

- Long-press **SEL** on any SEQ page restores one level of protected sequencer Undo.
- Undo snapshots step entry/clear, APPLY Q, REC/OVR/WAIT takes and HALF/DOUBLE operations; ordinary parameter knob edits are intentionally excluded.
- Long-press **GLO** opens **SEQ TOOLS**; SELECT chooses HALF/DOUBLE and SEL executes.
- **DOUBLE** duplicates the current A/B/C/FM pattern into a second half up to the existing 64-step limit. FM printed-ARP tick events follow the transform.
- **HALF** keeps the first half and removes the second; odd step lengths refuse the operation rather than rounding.
- DR transforms the complete 16-pad drum pattern together: 1→2→4 bars for DOUBLE and 4→2→1 for HALF. A 3-bar pattern refuses HALF.
- Pattern transforms live in the portable core, not the desktop UI, so the behaviour is suitable for the eventual hardware port.
- No sample audio is duplicated and no new audio DSP is added.
