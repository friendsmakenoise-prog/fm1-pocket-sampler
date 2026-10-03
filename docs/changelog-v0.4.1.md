# v0.4.1 — Global Transport

- PLAY/STOP is now one global transport control on every page.
- PLAY starts the shared 96-PPQN sequencer transport from tick zero, regardless of the currently displayed page.
- STOP resets transport position, halts the click pulse, disarms live sequence record, stops sequencer-triggered sampler voices and stops any active MASTER/MAN preview.
- The PLAY/STOP button LED now reflects global transport state rather than per-page preview state.
- Space mirrors global PLAY/STOP everywhere in the desktop simulator.
- Individual sampler audition remains on the keybed: PRE / GATE / 1SHOT / LOOP / TAIL in MASTER TRIM, chop keys in CHOP EDIT and cue/rehearsal keys in MAN+REC.
- v0.4.0 grid, swing, FREE/QNTZ/CURR timing, APPLY Q and click behaviour are otherwise unchanged.
