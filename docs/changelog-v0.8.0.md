# v0.8.0 — Phrase Recording + Project Persistence

## Added

- True held-note recording for normal FM POLY/MONO/CHORD performance.
- Key-down retains the existing QNTZ/FREE/CURR start-timing workflow; key-up writes actual performed duration.
- FM step-event gate range expands to **10–6400%** (up to the full 64-step pattern) without enlarging the event field.
- Printed ARP events remain **10–200%** because their gate is articulation relative to the generated arp unit.
- Tap **SAVE** writes a versioned project state file to `~/Documents/FM1 Projects/FM1_Last_Project.fm1p`.
- Hold **SAVE** reloads the default project slot.
- Project persistence covers sequence/drum data and mutes, FM patch/performance settings, mixer/FX/duck settings, tempo/click state, sampler chops/slices and A/B/C desktop source paths.

## Behaviour notes

- Pressing STOP or punching out of FM recording closes any still-held phrase at that transport position before resetting transport.
- In the compact shared poly-step representation, overlapping POLY/CHORD notes in one event use the longest held member as the shared duration; MONO remains last-note-wins.
- Desktop `.fm1p` files reference source audio rather than embedding large float sample buffers. If a source moved, non-audio project state still loads and the missing source is reported.
- SAVE is blocked during active record/count-in so a half-finished held phrase is not persisted accidentally.

## Validation

- Core test suite remains 7/7 passing.
- Added held-duration conversion/range assertions.
- Desktop source passes the C++ syntax integration check.
- Independent `.fm1p` serializer round-trip test passes with non-default sequence, synth, drum, mixer and sampler state.
