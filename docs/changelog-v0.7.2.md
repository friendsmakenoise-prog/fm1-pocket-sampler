# v0.7.2 — Assignable Duck Source

- MIXER DUCK source is no longer fixed to Drum Pad 01.
- On the DUCK layer, turn **PRESETS** to select Drum Pad 01–16.
- The selected pad number/name is shown on the mixer screen and status line.
- Live and sequenced drum hits share the same duck-source routing.
- Duck-source selection lives in portable `MixerFx` state for the eventual hardware port.
- v0.7.1 performance mutes/input safety and v0.7.0 sequencer Undo/HALF/DOUBLE remain unchanged.
- Hardware cost is negligible: one small pad-index state value and a comparison on each drum trigger.
