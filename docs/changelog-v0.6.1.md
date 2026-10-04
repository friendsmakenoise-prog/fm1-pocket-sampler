# v0.6.1 — Poly Drum Sequencer

- Replaced the v0.6.0 one-event DR sequence representation with 16 independent drum trigger lanes.
- Multiple drum pads can now trigger on the same 96-PPQN tick.
- Each pad lane has its own 1/8, 1/16, 1/32, 1/8T or 1/16T grid and independent 50–75% swing.
- DR pattern length is shared across pads and set in 1–4 bars; the selected pad automatically exposes the appropriate number of editable steps for its subdivision.
- Live QNTZ, FREE and CURR recording writes to the pad actually played, so simultaneous drum performances stack rather than overwrite.
- DR REC clears the complete drum pattern only when a fresh take actually begins; OVR preserves all untapped pads/events; WAIT still starts from the first played drum hit without count-in.
- APPLY Q on DR quantizes only the selected pad lane to that lane's grid/swing.
- SEL clears only the selected pad's current step/cell.
- Drum sequencer screen now follows the selected pad lane and pages its pattern 16 cells at a time.
- Added portable `DrumPattern` / `DrumLane` core with fixed allocation suitable for later hardware porting.
- Added dedicated drum-sequencer tests, bringing portable validation to 6 tests.
