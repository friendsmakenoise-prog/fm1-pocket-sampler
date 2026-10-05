# Architecture

## Goal

Keep the musical/DSP code portable so the same concepts can run inside:

1. the desktop development host; and
2. the eventual FM-1 firmware.

The desktop simulator is allowed to be wasteful where that speeds iteration. The FM-1 port is not.

## Layers

### Portable core

No GUI, desktop filesystem UI or FM-1-specific dependencies.

Current modules:

- `SampleBuffer` — convenient decoded sample abstraction for the host
- `Sampler` — slice playback, interpolation, voices, mono/poly and additive mixing
- `Slice` — per-chop start/end/gain/tune/playback metadata
- `Sequencer` / `SequenceTrack` — compact 64-step A/B/C/FM/DR event grids, per-track length/grid/swing/mute and shared BPM timing math
- `FmSynth` — v0.5 portable 6-operator FM integration core used to establish the synth UI/audio/sequencer architecture

Planned portable modules:

- `ChopMap` / sampler-track state — shared boundaries, master trim and track metadata
- explicit FM gate/note-off event metadata and richer microtiming
- richer portable `Mixer` state — pan/mutes/resampling bus; v0.6 desktop already controls five source gains and reserves two FX sends per channel
- `Filter` / `Envelope`
- compact hardware sample decoder (candidate: block IMA ADPCM)

The current A/B/C `TrackState` still lives in the desktop host because the workflow is being prototyped rapidly. Before hardware porting, the musical state—not the Raylib UI—should move into portable core types.

### Desktop platform

Responsible for:

- host filesystem
- WAV / MP3 / FLAC / OGG decoding
- desktop audio/MIDI
- development UI
- waveform rendering
- future sample-bank conversion/export
- simulation of FM-1 memory/voice budgets

### FM-1 platform

Added after hardware validation. Responsible for:

- 240 x 240 display
- physical encoders/buttons/keybed
- MIDI and USB transport
- audio input/output routing available on the target
- flash/filesystem access
- timers/RTOS integration
- compact sample-bank playback

## Audio strategy

Desktop defaults:

- float32 mono sample buffers
- 44.1 kHz output
- linear interpolation
- up to 8 voices per desktop sampler engine

Firmware target direction:

- compact stored sample format, decoded in blocks
- small shared sample-voice pool across A/B/C
- fixed-point/integer hot paths where useful
- no dependency on desktop audio codec libraries
- preserve the FM synth plus compact DRUM source alongside A/B/C; replace/validate the v0.5 desktop FM preview core against the stock fixed-point/msfa lineage on hardware

See `memory-budget.md` for the resource guardrails.


### Global track pitch

The portable sampler core carries a per-engine `globalSemitones` value. SAMPLE A/B/C each own one Sampler instance, so master tuning stays independent per sample track. Rendering combines `globalSemitones + slice.semitones` before calculating the playback increment. MASTER TRIM preview uses the same pitch ratio, keeping audition and chopped playback consistent.

### v0.5 instrument personalities

HOME separates **SAMPLER** and **SYNTH** at the UI layer only. Audio timing remains one system: shared 96-PPQN clock, BPM, click and PLAY/STOP. A/B/C sample tracks and the FM lane keep independent pattern length/grid/swing state. This means adding the synth does not fork the application into two unrelated modes.

The v0.5 desktop `FmSynth` is deliberately an integration core rather than a claim of bit-exact stock emulation. It uses the established six-operator/32-algorithm model and msfa routing topology so the UI, mixer and sequencer can be exercised now. The eventual FM-1 target should use/validate the source-level fixed-point lineage and actual hardware resource measurements before flashing.


### v0.6 groovebox structure

HOME exposes four UI areas: **SAMPLER**, **SYNTH**, **DRUM** and **MIXER**. The musical timeline has five top-level instruments (A/B/C/FM/DR) on the same shared 96-PPQN clock. DR is internally poly-sequenced: one shared 1–4-bar `DrumPattern` owns 16 fixed-capacity `DrumLane`s, one per pad, and each lane stores compact tick/velocity events with its own grid and swing. This allows coincident kick/hat/percussion triggers without turning them into audio tracks. DRUM playback still reuses the portable `Sampler` engine with 16 slices over one concatenated desktop sample bank; one-shot playback, tune, gain and choke behaviour therefore remain portable while the eventual compressed hardware bank format stays open.

MIXER is the shared A/B/C/FM/DR sound-shaping and performance surface. In addition to levels, filter/comp/duck and two shared effect sends, v0.7.1 gives each channel a pre-send performance mute addressed by the first five white keys. Muting a channel stops new dry/send feed without clearing shared delay state, so existing repeats decay naturally. v0.7.2 moves the duck trigger source into portable MixerFx state so any of the 16 drum pads can drive the shared duck envelope; the desktop DUCK layer selects it with PRESETS. v0.7.3 adds a desktop/control-routing-only temporary FX excursion: outside SEQ, FX visits Delay Send then Lo-fi Send and restores the exact prior instrument/page/mixer strip without disturbing the underlying audio/transport state. v0.7.4 adds a true attack stage to the portable duck envelope (10 ms attack / 120 ms release defaults) and maps its timing pair to PRESETS/ALGORITHM on FX MASTER; SYNTH ARP pattern selection moves to PRESETS. v0.7.5 adds portable per-lane drum performance mutes: DRUM PAD MUTE mode toggles the 16 `DrumLane` mute states without modifying event data, while sequencer playback simply skips muted lanes and leaves already-playing tails alone.

## v0.8.0 phrase + project-state architecture

v0.8.0 adds true held-note phrase capture without introducing a second note representation. Normal FM step events still store MIDI-compatible note numbers, velocity and a compact gate percentage; key-down chooses/writes the event start and key-up converts elapsed 96-PPQN ticks into gate length. The 16-bit gate field now allows 10–6400% for step events (up to 64 steps). Printed ARP tick events intentionally remain 10–200% because their gate is articulation relative to each generated arp unit.

Project persistence is a versioned FM-1 state format, not a Standard MIDI File. That is deliberate: MIDI can represent FM pitches/velocity/timing well, but it does not natively describe sampler chop boundaries, source references, drum-lane performance mutes, mixer send state, duck source/attack/release or FM patch parameters. The desktop `.fm1p` state therefore stores those instrument-native concepts directly. A/B/C audio remains external in the desktop prototype and is reloaded by source path; hardware can replace those references with addresses/IDs inside the compressed native sample bank.
