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
- a fourth **FM synth sequencer lane** sharing the same clock/transport
- resampling/destructive workflows planned to make the tight hardware budget part of the instrument

The Akai MPC-style chop workflow is a reference point, but the interface is being redesigned around the controls actually available on the FM-1.

> **Development flag — v0.3.0:** the Sequencer Foundation build is our first **Playable Groovebox Checkpoint**. Its A/B/C sequencing workflow is considered a protected baseline: future changes should preserve its speed and immediacy unless there is a clear usability win.

## Current milestone: v0.5.4 — Workflow Lock (v0.5.x complete)

The v0.5.x desktop workflow is now treated as a completed baseline before the project moves into 0.6.x:

- **SEQ is now a two-way shortcut**: enter the current instrument's sequencer, then press SEQ again to return to the exact working page you came from (ARP, SYNTH, ENV, EDIT, etc.)
- live ARP printing no longer double-monitors an already printed event on the same clock edge during second-pass/OVR recording, removing the accidental loop-boundary doubling while preserving intentional >100% NOTE EDIT overlaps
- live ARP output still prints into the FM lane as actual MIDI note events while REC / OVR / WAIT is active
- printed notes retain their dedicated **96-PPQN tick-resolution lane**, so `1/32`, `1/8T` and `1/16T` timing remains independent of the visible FM step grid
- FM NOTE EDIT still provides chronological event selection and **10–200%** gate/length editing
- the global A / B / C / FM REC / OVR / WAIT, count-in and click-subdivision workflow remains unchanged

**v0.5.x workflow lock:** this is the final 0.5-series polish build. Larger structural additions such as Mixer/Drum pages belong to 0.6.x rather than expanding the current milestone further.

**Important engine note:** v0.5.0 establishes the complete UI/audio/sequencer architecture with a lightweight DX7-compatible preview core. Its 32 algorithm-routing topology follows the Apache-licensed Google msfa lineage identified in the stock FM-1, but this desktop core is **not yet a bit-exact port of the stock fixed-point synth**. That gives us a playable integration target now without pretending the hardware DSP port is already finished. Patch/SysEx fidelity and the hardware fixed-point core remain later validation work.

### HOME / instrument split

HOME is navigation, not an audio-mode switch. Choosing SAMPLER or SYNTH changes which editing surface the controls address; the transport and sequencer keep running underneath.

- turn **SELECT** to choose SAMPLER / SYNTH
- press **SEL** (or Enter in the desktop build) to enter the highlighted personality
- **HOME** always returns to the two-way menu
- **PLAY/STOP** remains global even while HOME is open

### SYNTH quick start

1. Press **HOME**, choose **SYNTH**, then press **SEL**.
2. Play the keybed immediately; QWERTY uses the same 24-key F-based map as the sampler.
3. Turn **PRESETS** to audition the starter FM patches.
4. Turn **ALGORITHM** to move through the 32 FM algorithms.
5. Use **SELECT** (or SEL) to choose OP1–OP6. K1–K4 edit operator level / coarse / fine / detune.
6. Press **ENV** for four-stage operator envelope editing; press **LFO** for LFO / feedback / synth level.
7. **OCT- / OCT+** shift the synth keybed by octave outside SEQ.
8. Press **SEQ** while in SYNTH to edit/record the dedicated FM lane. Press **SEQ again** to return directly to the synth page you came from. The same grid, swing, FREE/QNTZ/CURR and APPLY-Q workflow is used.

## Synth performance quick start

1. Enter **SYNTH**, then press **ARP** to open the PERFORMANCE page.
2. **K1** chooses `POLY`, `MONO`, `CHORD` or `ARP`.
3. **K2** chooses the chord shape. `SINGLE` gives a normal held-note arp; choosing a chord gives one-finger chord/arp behaviour.
4. In `POLY`, hold 2–6 notes and press **SEL** to capture a USER chord shape.
5. **SELECT** chooses arp pattern (`UP`, `DOWN`, `UPDN`, `RND`), **K3** chooses arp rate and **K4** controls gate.
6. Press **SEQ** from SYNTH to edit the FM lane; press **SEQ again** to jump straight back to PERFORMANCE/ARP. In POLY, repeated keys on the selected step build/toggle a chord; MONO writes/replaces a single note; CHORD writes the expanded chord as actual MIDI notes. In ARP, live recording prints the generated arp notes themselves at the arp's own timing division.

## Sequencer quick start

1. Load/chop samples on A, B and/or C as normal.
2. Press **SEQ**.
3. In SAMPLER, select A/B/C with the final three keys. In SYNTH, the sequencer automatically edits the dedicated FM lane.
4. Use **PRESETS** to choose the active lane's grid (`1/8`, `1/16`, `1/32`, `1/8T`, `1/16T`) and **ALGORITHM** for that track's swing.
5. Use **K1** for sequence length and **K2** to choose a step. Press a chop key to place it precisely.
6. For live recording, use **OCT-** to choose `QNTZ`, `FREE` or `CURR`, then press **REC** on any sequence lane to cycle `REC / OVR / WAIT`.
7. In `FREE`, performed timing is retained. Press **FX** on the SEQ page to **APPLY Q** afterwards; notes move to the nearest current swung grid and their old unquantized timing is removed.
8. Press **ARP** on the SEQ page to toggle the click track. Turn **SELECT** to choose click subdivision. Press **GLO** on any SEQ lane to cycle count-in OFF / 1 BAR / 2 BAR. **SEL** clears the currently selected step. On the FM lane, press **EDIT** for NOTE EDIT; K2 selects events and K4 changes their length from 10–200%.

Sequencer controls:

- **PRESETS** — active track grid resolution: 1/8 / 1/16 / 1/32 / 1/8T / 1/16T
- **ALGORITHM** — active track swing, 50–75% (straight grids)
- **K1** — length (1–64 steps)
- **K2** — edit step; in FM NOTE EDIT, select recorded FM event
- **K3** — BPM
- **K4** — velocity; in FM NOTE EDIT, selected-event gate/length 10–200%
- **OCT-** — cycle `QNTZ` / `FREE` / `CURR` live-record timing
- **OCT+** — mute active sequence track
- **FX** — APPLY Q to the active sequence track
- **ARP** — click on/off while on SEQ
- **SELECT (SEQ)** — click subdivision: 1/4 / 1/8 / 1/16 / 1/8T / 1/16T
- **GLO (SEQ)** — count-in: OFF / 1 BAR / 2 BAR
- **EDIT (FM SEQ)** — toggle normal step edit / NOTE EDIT
- **SEL** — clear selected step
- **PLAY/STOP** — global transport from every page; STOP also silences active audition/sample voices
- **SEQ** — enter the current instrument's sequencer; press again to return to the last non-SEQ working page
- **REC (ANY SEQ)** — OFF → REC → OVR → WAIT; REC auto-switches to OVR after the armed lane's first loop

A/B/C/FM lengths, grids and swing settings are independent while BPM, PLAY/STOP and click remain global. Grid resolution determines how much musical time each step represents: for example, A can run 16 steps at 1/16 for one bar while C runs 32 steps at 1/32 for one bar of hi-hats.

**v0.4.1 transport rule:** PLAY/STOP means the same thing on HOME, EDIT, SEQ and future pages. PLAY starts A/B/C from tick zero; STOP halts the transport, click output, sequencer voices and any currently sounding edit audition. PRE/GATE/1SHOT/LOOP/TAIL and MAN rehearsal remain keybed-driven audition tools.

**v0.4.2 groove rule:** BPM/transport/click stay shared, but each sequence track owns its own grid and swing. Changing C to 1/32 for hi-hats no longer changes A or B. Live QNTZ and APPLY Q always use the active track's own grid/swing. FREE timing also retains its raw 96-PPQN performance tick, so changing a track's grid before APPLY Q does not move the performance prematurely.


### v0.5.2 global recording workflow

- `REC` — fresh first pass. Only the armed A/B/C/FM lane is cleared when recording actually starts; after one complete loop of that lane the mode automatically becomes `OVR`.
- `OVR` — nondestructive at lane level. FM merges notes into chord events; sampler lanes replace only the touched destination step because they store one chop per step.
- `WAIT` — first key/chop becomes step 01 and starts the shared transport immediately; count-in is intentionally bypassed.
- `COUNT-IN` — OFF / 1 BAR / 2 BAR for REC and OVR, selected with GLO on any SEQ page.
- `CLICK DIV` — turn SELECT on any SEQ page for 1/4 / 1/8 / 1/16 / 1/8T / 1/16T. This is independent of the active track quantize grid.

### v0.5.3 arp print + note length

When SYNTH PERFORMANCE is in `ARP`, live FM recording no longer writes the source root/chord as the sequence event. Each generated arp note is printed at its exact 96-PPQN tick, using the arp rate as its rhythmic unit and the live arp gate as its starting note length. The printed stream is stored independently of the visible FM step grid, so a 1/32 arp does not collapse merely because the lane is currently displayed at 1/16.

On **FM SEQ**, press **EDIT** to enter NOTE EDIT. K2 walks through all active FM events in chronological order (normal step events plus printed arp events) and K4 edits the selected event's gate from 10–200%. Above 100% intentionally overlaps the next rhythmic unit for legato/groove. Press EDIT again to return to normal K2=STEP / K4=VEL operation.


### v0.5.4 workflow lock

SEQ now remembers the last non-sequencer page independently for SAMPLER and SYNTH. From SYNTH PERFORMANCE/ARP, for example, `SEQ → SEQ` is now a direct round trip rather than requiring HOME navigation. During active FM ARP printing, a stored printed event on the same arp clock edge is suppressed from monitor playback while the held live arp generates/replaces it; releasing the source keys restores normal printed-sequence playback. Intentional note overlaps created with NOTE EDIT above 100% remain untouched.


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

## Synth control map

- **HOME** — choose SAMPLER / SYNTH
- **PRESETS** — starter FM patch selection
- **ALGORITHM** — FM algorithm 1–32
- **SELECT / SEL** — select OP1–OP6 on the main synth page
- **K1 / K2 / K3 / K4** — operator LEVEL / COARSE / FINE / DETUNE
- **ENV** — operator envelope page; SELECT chooses stage, K1 rate, K2 level, K3 operator, K4 synth level
- **LFO** — K1 rate, K2 depth, K3 feedback, K4 synth level
- **GLO** — synth voice/global page; SEL toggles MONO/POLY
- **OCT- / OCT+** — synth octave range outside SEQ
- **SEQ** — enter the shared sequencer on the dedicated FM lane
- **PLAY/STOP** — same global transport as the sampler


### v0.5.3 synth performance / sequence controls

- **ARP** — opens SYNTH PERFORMANCE outside SEQ; remains CLICK on/off inside SEQ
- **K1** — POLY / MONO / CHORD / ARP
- **K2** — chord shape
- **K3** — arp rate
- **K4** — gate
- **SELECT** — arp pattern
- **SEL** — capture USER chord from 2–6 currently held notes
- FM sequence steps can hold up to **6 notes**; quantize treats the chord as one timed event
- in ARP + live record, generated notes print at exact arp ticks rather than storing the source root/chord
- on FM SEQ, **EDIT** toggles NOTE EDIT; K2 selects events and K4 edits 10–200% gate/length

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
