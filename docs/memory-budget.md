# FM-1 B-Boy Edition — memory and storage budget

This is the resource guardrail for the project. It deliberately separates the comfortable desktop simulator from what can plausibly live on the FM-1.

## What the current reverse engineering tells us

The public V13 architecture map for the FM-1 identifies:

- a 1 MiB NOR flash image
- stock `app.bin` of about **569 KiB**
- stock static RAM of about **132.5 KiB** (`.data` + `.bss`) before stacks, heap and live audio/UI allocations
- a **340 KiB VM region** used by configuration/KV storage
- a **72 KiB USR region** used for user patch storage
- a 240 x 240 RGB565 display
- 44.118 kHz, 64-sample-block stock audio processing
- a 240 MHz JieLi AC791N/WL82-family target

Source/reference: `AL-255/FM-1-RE`, `docs/architecture.md`. These values describe the analysed stock firmware; they are not yet a promise of how much RAM/flash a replacement firmware can safely claim.

## Desktop representation is intentionally NOT the firmware representation

The desktop `SampleBuffer` currently stores mono samples as 32-bit floats:

| Desktop representation | Approx bytes/sec |
|---|---:|
| 44.1 kHz mono float32 | 176,400 |

That means three one-second desktop samples already require about 517 KiB for sample payload alone. This is fine on a Mac and impossible as the final FM-1 strategy.

The desktop format exists to make development and debugging easy.

## Candidate hardware sample formats

Approximate payload only, excluding small block headers/metadata:

| Format | Approx bytes/sec | 72 KiB duration |
|---|---:|---:|
| 44.1 kHz / 16-bit mono PCM | 88,200 | ~0.84 sec |
| 22.05 kHz / 16-bit mono PCM | 44,100 | ~1.67 sec |
| 44.1 kHz / 4-bit ADPCM | 22,050 | ~3.34 sec |
| 22.05 kHz / 4-bit ADPCM | 11,025 | ~6.69 sec |
| 16 kHz / 4-bit ADPCM | 8,000 | ~9.22 sec |
| 11.025 kHz / 4-bit ADPCM | 5,513 | ~13.37 sec |

The 72 KiB column is deliberately conservative because that USR region is the only obvious stock user-storage region. A full replacement firmware may be able to reclaim more flash, but we should not budget against the 340 KiB VM region or other stock areas until hardware tests prove that safe.

## Cheap features — keep them

The following consume little compared with audio payloads:

- master trim points
- 8 / 16 / 24 / manual chop markers
- shared chop boundaries
- three A/B/C track state records
- MONO/POLY flags
- slice tune/level metadata
- sequencer note/event data
- swing/quantise/pattern metadata
- PRE/GATE/1SHOT/LOOP/TAIL audition state

These are measured in bytes or low kilobytes, not hundreds of kilobytes.

## Amber flags

### Sample voice count

The desktop currently allows 8 voices per sampler engine, so three tracks can theoretically produce 24 sample voices. That is a desktop convenience, not a firmware commitment. The hardware version should probably use one **shared sampler voice pool** (initial hypothesis: 6-8 voices total) and benchmark it against the FM synth and FX load.

### Full-screen graphics

A single 240 x 240 RGB565 framebuffer is about **112.5 KiB**. Avoid duplicating full framebuffers or storing a frame-by-frame B-Boy boot animation. The boot artwork should be a compact bitmap/mask or procedural reveal using the stock/display buffer strategy.

### General-purpose codecs

MP3/FLAC/OGG support belongs in the desktop preparation tool. The FM-1 should receive one compact native sample-bank format rather than carrying multiple large decoders.

### Floating point

The stock synth is heavily fixed-point. The portable sampler DSP currently uses float/double because it is convenient on desktop. The firmware port should move hot audio paths to fixed-point/integer arithmetic where practical and benchmark before committing to a final design.

## Working hardware rule

Until the physical FM-1 is profiled, design new features as if:

1. **audio payload is scarce**;
2. **metadata is cheap**;
3. **CPU-heavy polyphony is not free**;
4. **desktop codecs/UI are not firmware dependencies**;
5. destructive trim/resample/bounce is a feature, not merely a compromise.

This keeps the B-Boy Edition architecture honest while leaving room to discover a larger usable budget later.


### Master tune cost

MASTER TUNE adds only one floating-point control value per sampler engine in the desktop/reference core (three values total for A/B/C). The eventual fixed-point firmware implementation can store the same state in a few bytes per track. It does not duplicate sample audio or materially change the memory budget.


## v0.3 sequencer cost

The v0.3 sequencer deliberately stores events rather than audio. Each sampler track has at most 64 step records containing an active flag, chop index and velocity, plus a few bytes of track state. Even allowing for C++ structure padding, the three-track grid remains in the low-kilobyte range on desktop and can be packed much tighter in firmware. Independent track length, quantise state, BPM, mute and edit cursors do not materially change the audio-memory budget.

The expensive part remains the voices that those events trigger, not the sequence data itself. The real FM-1 port should therefore keep the compact event model and benchmark a shared sampler voice pool.

## Near-term feature cost (v0.3.3 planning)

The next proposed musical features are inexpensive in RAM/flash compared with sample payloads:

- **sequencer grid/quantise divisions** — a few bytes of state plus timing arithmetic; effectively negligible storage cost;
- **click/metronome** — can be generated procedurally from a short impulse/noise/envelope, so it needs almost no sample storage and only tiny runtime state;
- **FM/DX-style sequence track** — sequence events are metadata and remain low-kilobyte at most. The real cost is the FM synthesis engine/voice CPU and its working state, not the note grid;
- **pattern banks/song chains** — cheap enough to keep many patterns if events are packed; storage scales with event count rather than audio duration.

The main constraints remain sample-bank flash, the real measured dynamic RAM headroom, display buffering, and simultaneous DSP/voice load. A fourth FM sequence track is therefore much more plausible than adding another stream of recorded audio.

## v0.4 transport / groove cost

The 96-PPQN transport does **not** store 96 events per quarter note. It is only the scheduler resolution. Each sampler track still owns at most 64 event slots. v0.4 adds a small timing offset and FREE/quantized flag to each event. v0.4.2 also retains one raw 96-PPQN capture tick for FREE events and moves grid/swing into per-track state. Even at 64 events × 3 tracks this remains low-kilobyte metadata on desktop and can be packed more tightly on hardware; the extra timing fidelity is tiny compared with sample payloads.

The click is procedural and therefore uses no sample flash. The more relevant hardware cost is the increased scheduler wake-up rate (96 ticks per quarter note), which is tiny compared with audio-rate DSP but should still be benchmarked alongside FM synthesis and sample voice decoding on the real unit.


## v0.5.3 printed-ARP metadata cost

Printed arp notes are still metadata, not audio. The portable core uses one fixed-capacity FM tick lane of **256 events**. In the current C++17 desktop/core layout, `TickNoteEvent` is 16 bytes and the complete `TickNoteLane` is **4,104 bytes (~4.0 KiB)**. That capacity covers the densest currently supported case: a 64-step FM pattern at 1/8 resolution (3072 ticks) filled with 1/32 arp events (256 notes). A firmware build can pack the same fields more tightly if needed.

This does not change the sample-audio flash budget. It is a modest metadata trade-off for preserving arp timing independently of the visible step grid.


## v0.7.0 sequencer tools / Undo cost

HALF and DOUBLE operate entirely on sequencer event metadata; they do **not** copy sample audio and add no ongoing DSP load. The transforms are bounded by the existing 64-step A/B/C/FM capacity, 256-event FM printed-ARP lane and four-bar DR limits.

The desktop reference implementation keeps one complete snapshot of the affected sequence lane (or the full DR pattern) for single-level Undo. That is intentionally simple for development. The hardware port should store the same one-level concept in a compact tagged/union representation and pack events tightly rather than reproducing desktop C++ padding. The expected cost remains in the low-kilobyte class and is minor next to sample payloads, delay memory and display buffering.

## v0.7.1 mixer mute / input-safety cost

The five mixer performance mutes add five boolean channel-state flags plus five tiny de-click gain states in the existing mixer loop. They do not allocate audio buffers, duplicate samples or add a new DSP processor. The page-input safety work is control routing only. On firmware these additions are effectively negligible compared with sample payloads, delay memory and voice DSP.



## v0.7.2 assignable duck-source cost

Duck-source selection adds one bounded Drum Pad index (01–16) to portable mixer state and one integer comparison when a drum voice is triggered. It allocates no audio buffer, does not increase the duck DSP path, and has no meaningful effect on the hardware budget.


## v0.7.3 quick-FX navigation cost

The FX1 → FX2 → return shortcut stores only a temporary instrument/page/mixer-view return target plus one active flag. It allocates no audio buffers, adds no DSP processor and does not duplicate effect state. Hardware cost is negligible control metadata.

## v0.7.4 duck attack / control-refinement cost

The duck attack stage adds one attack-time value plus a tiny amount of envelope state (remaining ramp frames and one step value). It does not allocate a buffer and adds only a few arithmetic operations while the attack ramp is active. Moving ARP pattern selection to PRESETS and duck release to ALGORITHM is control routing only. Hardware cost remains negligible relative to sample storage, delay memory and voice DSP.


## v0.7.5 drum performance-mute cost

The 16 drum-lane performance mutes add one boolean state per `DrumLane` in the current portable representation. An embedded build can pack the same information into a 16-bit mask (2 bytes) if desired. Playback adds one mute check per drum lane before scanning its stored events. No audio buffer, envelope, codec state or additional voice is allocated, so the hardware impact is effectively negligible.

## v0.8.0 phrase/persistence cost

True phrase recording does **not** add per-event RAM: it reuses the existing 16-bit FM `gatePercent` field, expanding its allowed range from 200% to 6400%. Runtime key-held capture needs only small temporary per-note bookkeeping and can be reduced/packed on firmware. Project SAVE/LOAD is cold-path storage work rather than audio-DSP load; the desktop serializer is intentionally not part of the audio callback. Even the deliberately simple v0.8 desktop binary layout is roughly **~22 KiB worst-case** for fully populated sequence/drum metadata, synth/mixer/sampler edit state and short source paths, excluding sample audio. A firmware-specific packed layout can be smaller. On hardware, project state should be written outside the real-time audio path, with sample audio kept in the compressed bank rather than duplicated as decompressed PCM.
