# FM-1 B-Boy Edition

Experimental desktop-first sampler/groovebox firmware project targeting the M-VAVE FM-1.

## The idea

Treat the FM-1 like a tiny late-1990s sampler that happens to contain an FM synth:

- three independent sampler tracks: **SAMPLE A / B / C**
- up to **24 chops per sample track**
- master trim and master tune before chopping
- equal or manual/lazy punch chopping
- **LINK CHOPS on by default** for contiguous break slicing, with optional FREE boundaries
- per-track mono/poly playback
- three simultaneous sampler sequence tracks with independent pattern lengths
- FM synthesis retained as an additional sound source for the later sequencer
- resampling/destructive workflows planned to make the tight hardware budget part of the instrument

The Akai MPC-style chop workflow is a reference point, but the interface is being redesigned around the controls actually available on the FM-1.

> **Development flag — v0.3.0:** the Sequencer Foundation build is our first **Playable Groovebox Checkpoint**. Its A/B/C sequencing workflow is considered a protected baseline: future changes should preserve its speed and immediacy unless there is a clear usability win.

## Current milestone: v0.4.2 — Per-Track Groove Grids

The desktop sandbox now includes:

- orange FM-1-inspired front-panel skin and B-Boy Edition startup reveal
- WAV / MP3 / FLAC / OGG desktop import
- three sample tracks selected by the final three physical keys
- master START / END / TUNE / TRACK LEVEL before chopping
- PRE / GATE / 1SHOT / LOOP / TAIL trim audition
- 8 / 16 / 24 / MANUAL chop modes
- shared-boundary LINK CHOPS editing, default **ON**
- optional FREE independent chop boundaries
- sequential manual punch chopping with undo, live playhead/boundary feedback, rehearsal from any existing chop, per-slice tune/level and per-track MONO/POLY
- **three simultaneous A/B/C sequencer tracks**
- independent **1–64 step** length for each sequence track
- per-step chop and velocity editing
- live record / overdub with **QNTZ / FREE / CURR** timing modes
- destructive post-record **APPLY Q** that moves FREE events to the nearest current swung grid and clears the old timing
- independent per-track **1/8 / 1/16 / 1/32 / 1/8T / 1/16T** sequence grids on a shared **96 PPQN** transport
- independent per-track **50–75% swing** on straight grids
- procedural quarter-note click track with bar accent
- **global PLAY/STOP transport from every page**, with STOP silencing sequencer voices and active auditions
- per-track sequencer mute
- 40–240 BPM global sequencer tempo

## Sequencer quick start

1. Load/chop samples on A, B and/or C as normal.
2. Press **SEQ**.
3. Select A/B/C with the final three keys.
4. Select A/B/C, then use **PRESETS** to choose that track's grid (`1/8`, `1/16`, `1/32`, `1/8T`, `1/16T`) and **ALGORITHM** for that track's swing.
5. Use **K1** for sequence length and **K2** to choose a step. Press a chop key to place it precisely.
6. For live recording, use **OCT-** to choose `QNTZ`, `FREE` or `CURR`, then arm **REC** and press **PLAY/STOP**.
7. In `FREE`, performed timing is retained. Press **FX** on the SEQ page to **APPLY Q** afterwards; notes move to the nearest current swung grid and their old unquantized timing is removed.
8. Press **ARP** on the SEQ page to toggle the click track. **SEL** clears the currently selected step.

Sequencer controls:

- **PRESETS** — active track grid resolution: 1/8 / 1/16 / 1/32 / 1/8T / 1/16T
- **ALGORITHM** — active track swing, 50–75% (straight grids)
- **K1** — length (1–64 steps)
- **K2** — edit step
- **K3** — BPM
- **K4** — velocity
- **OCT-** — cycle `QNTZ` / `FREE` / `CURR` live-record timing
- **OCT+** — mute active sequence track
- **FX** — APPLY Q to the active sequence track
- **ARP** — click on/off while on SEQ
- **SEL** — clear selected step
- **PLAY/STOP** — global transport from every page; STOP also silences active audition/sample voices
- **REC** — live record / overdub arm

The three track lengths, grids and swing settings are independent while BPM, PLAY/STOP and click remain global. Grid resolution determines how much musical time each step represents: for example, A can run 16 steps at 1/16 for one bar while C runs 32 steps at 1/32 for one bar of hi-hats.

**v0.4.1 transport rule:** PLAY/STOP means the same thing on HOME, EDIT, SEQ and future pages. PLAY starts A/B/C from tick zero; STOP halts the transport, click output, sequencer voices and any currently sounding edit audition. PRE/GATE/1SHOT/LOOP/TAIL and MAN rehearsal remain keybed-driven audition tools.

**v0.4.2 groove rule:** BPM/transport/click stay shared, but each sequence track owns its own grid and swing. Changing C to 1/32 for hi-hats no longer changes A or B. Live QNTZ and APPLY Q always use the active track's own grid/swing. FREE timing also retains its raw 96-PPQN performance tick, so changing a track's grid before APPLY Q does not move the performance prematurely.


## Manual chop quick start

1. Choose **MAN** with PRESETS and arm **REC**.
2. Hit **S01**. It is locked to MASTER START and always starts a fresh audition pass from the beginning of the master region.
3. Watch the red playhead cross the waveform. Tap **S02**, then **S03**, and so on as the sample plays. Each accepted key stamps a labelled shared boundary in real time.
4. While REC stays armed, **any already-created chop key becomes a rehearsal/cue key**. If S06 is next, pressing S05 restarts from Chop 5; pressing S03 gives you a longer run-up. The existing map is not changed.
5. The display shows the cue start, expected next capture key and current playback position. **SEL** while MAN+REC is armed, or desktop **Backspace**, undoes the most recent boundary.
6. Disarm REC when the chop map feels right, then fine-tune shared boundaries normally with LINK CHOPS.

Manual capture remains sequential for new boundaries, while existing chops double as non-destructive rehearsal points.

## Sampler control map

- **MASTER** — output level
- **SELECT** — MASTER TRIM / CHOP EDIT
- **PRESETS** — 8 / 16 / 24 / MANUAL chops
- **ALGORITHM** — zoom, automatically centred on the current edit focus
- **K1 / K2** — master start/end in TRIM, selected chop start/end in CHOP
- **K3** — MASTER TUNE in TRIM; selected chop tune in CHOP
- **K4** — current sample track level in TRIM; selected chop level in CHOP
- **OCT-** — LINK CHOPS on/off
- **OCT+** — current sample track MONO/POLY
- **PLAY/STOP** — global transport everywhere; individual sample/trim audition stays on the keybed
- **REC** — arm sequential manual punch chopping outside SEQ; S01 starts the pass, S02..S24 add chop starts
- first five white keys in MASTER TRIM — PRE / GATE / 1SHOT / LOOP / TAIL
- first 24 keys in CHOP EDIT — chop triggers / selection; in MAN+REC they become sequential chop-start punches
- final 3 keys — SAMPLE A / B / C

Desktop QWERTY mapping follows the displayed F-based bed:

`Z S X D C F V B H N J M | Q 2 W 3 E 4 R T 6 Y 7 U`

## macOS quick start

One-time requirements:

```bash
xcode-select --install
brew install cmake
```

Then from the repository folder:

```bash
rm -rf build
./scripts/build-macos.sh
```

The build helper explicitly uses the active macOS SDK, builds the app, runs tests and opens the resulting `.app`.

## Repository hygiene

Generated build output and macOS `.DS_Store` files are ignored by `.gitignore`. If an older checkout still has generated files tracked, run once:

```bash
./scripts/clean-git-tracking.sh
```

Then commit the removals shown in GitHub Desktop.

## Hardware-budget rule

Desktop import/decode is intentionally luxurious. The FM-1 target will not keep full samples as 32-bit floats or carry desktop MP3/FLAC/OGG decoders. Sequence events are tiny metadata and are intentionally designed to be hardware-cheap. See `docs/memory-budget.md`.

## Status

This remains a desktop simulator, **not flashable FM-1 firmware**. No firmware should be flashed until the recovery/unbrick path and target resource budget have been validated on the physical unit.
