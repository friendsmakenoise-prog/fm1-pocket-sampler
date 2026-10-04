# v0.6.2 — Mixer FX + Dynamics

Turns the v0.6.1 level-only mixer into the shared sound-shaping/routing surface while deliberately dropping dedicated reverb from the target effect budget.

## Per-channel inserts

A/B/C/FM/DR each own:

- bipolar filter macro: low-pass ← open → high-pass
- compressor amount macro
- kick-triggered duck depth
- FX1 delay send
- FX2 lo-fi send
- reserved FX3 send state

## Shared processing

- FX1 delay: ROOM, SLAP, 1/8, dotted 1/8, 1/16 and 1/16T modes
- adjustable feedback with a gently damped feedback path
- FX2 lo-fi: parallel bit-depth + sample-rate reduction / soft-drive character
- master compressor after music buses and shared returns
- event-driven duck envelope triggered directly by Drum Pad 01 rather than audio detection
- adjustable duck release

Zero shared-send values keep the corresponding processor dormant until it is actually used; the delay remains alive only while it has a tail.

## Mixer controls

- EDIT: LEVEL → FILTER → COMP → DUCK → LEVEL
- FX: FX1 DELAY SEND → FX2 LOFI SEND → LEVEL
- GLO: shared FX/master page
- K1/K2/K3/K4/SELECT address A/B/C/FM/DR on five-channel layers
- FX MASTER uses K1 delay mode, K2 feedback, K3 lo-fi character, K4 master compression and SELECT duck release

The click track intentionally bypasses these music effects so count-in/metronome behaviour stays clear and predictable.
