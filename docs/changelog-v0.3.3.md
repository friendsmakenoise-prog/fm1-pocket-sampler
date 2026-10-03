# v0.3.3 — Manual Chop Rehearsal / Cue

- Keeps REC as the explicit arm control for MAN chop capture.
- Existing captured chop keys now act as non-destructive rehearsal/cue points while MAN+REC is armed.
- If S06 is the next boundary, S01..S05 can restart playback from their own chop start without changing the chop map.
- The next uncreated key remains the only key that can create the next boundary.
- Cue playback continues through the following chops to MASTER END, allowing a short or long musical run-up before the next punch.
- Adds a distinct cue marker/highlight on the waveform and virtual keybed.
- MAN REC HUD now shows the current FROM/CUE chop and the next capture key.
- Undo keeps the cue state valid when stepping the chop map backwards.
- Preserves the v0.3.0 Playable Groovebox Checkpoint sequencer behaviour.
