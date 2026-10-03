# v0.4.2 — Per-Track Groove Grids

- Grid resolution is now independent for sequence tracks A/B/C.
- Swing is now independent for sequence tracks A/B/C.
- BPM, 96-PPQN clock, click and global PLAY/STOP remain shared.
- PRESETS on SEQ edits only the selected track's grid.
- ALGORITHM on SEQ edits only the selected track's swing.
- Live QNTZ, CURR playhead logic and APPLY Q use each track's own timing map.
- Pattern duration is calculated from each track's own length × ticks-per-step.
- FREE-recorded events now retain their raw 96-PPQN transport tick as well as their display offset, so changing a track's grid before APPLY Q does not move the unquantized performance first.
- The v0.3.0 sequencer workflow and v0.4.1 global transport behaviour are preserved.
