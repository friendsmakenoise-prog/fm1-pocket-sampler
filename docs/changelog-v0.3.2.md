# v0.3.2 — Reliable Manual Chop + Live Feedback

- Reworks MAN+REC state so the expected key is tracked explicitly instead of being inferred from the current slice count.
- S01 now always restarts a clean capture pass from MASTER START.
- S02..S24 stamp boundaries at the live audition playhead in strict keyboard order.
- S01 can restart playback during an existing pass without destroying already captured boundaries.
- Keeps the waveform framed to the MASTER region during capture so the playhead and all placed chops remain visible.
- Adds a thicker red live playhead and labelled manual boundaries on the waveform.
- Adds an on-screen MAN REC HUD with next expected key, current playback position, chop count and undo hint.
- Highlights captured keys and the next expected key on the virtual keybed.
- SEL / Backspace undo now also restores the correct next expected key.
- Preserves the v0.3.0 Playable Groovebox Checkpoint sequencer behaviour.
