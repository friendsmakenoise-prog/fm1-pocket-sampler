# Development milestones

## v0.3.0 — Playable Groovebox Checkpoint ⭐

**Important development flag.** This is the first build the project regards as a genuinely playable groovebox rather than only a sampler prototype.

The protected baseline introduced here is:

- simultaneous Sample A/B/C sequencing
- independent 1–64-step track lengths
- direct per-step chop editing
- live record / overdub with step quantise
- fast A/B/C track switching
- a sequencer workflow that remains understandable from the FM-1 front panel

Future development can extend this workflow, but should avoid making the core sequencer slower or more menu-heavy without a clear musical benefit.

## v0.3.1 — Manual Chop + Track Level

Repairs manual chopping around a sequential keybed workflow and adds per-track master level while preserving per-chop level.


## v0.3.2 — Manual Capture Reliability

Hardens the performance-style manual chopping workflow and adds visible live playhead/boundary feedback without changing the protected v0.3.0 sequencer workflow.
