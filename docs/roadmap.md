# Roadmap

## Phase 0 — portable sampler core

- [x] WAV PCM import core
- [x] slice model
- [x] pitch playback
- [x] multi-voice playback
- [x] mono/poly sampler mode
- [x] additive rendering for multi-track mix
- [ ] move master-trim/chop-map track state into portable core

## Phase 1 — B-Boy desktop sampler

- [x] real desktop audio
- [x] waveform display
- [x] WAV / MP3 / FLAC / OGG desktop import
- [x] 8 / 16 / 24 equal chops
- [x] sequential manual punch chops + undo + rehearsal/cue from existing chops
- [x] master trim + master tune before chopping
- [x] per-track master level plus per-chop level
- [x] PRE / GATE / 1SHOT / LOOP / TAIL trim audition
- [x] shared-boundary LINK CHOPS editing
- [x] optional FREE independent boundaries
- [x] zoom and desktop pan
- [x] hardware-style auto-centred zoom
- [x] three independent Sample A/B/C tracks
- [x] final three keys as A/B/C selectors
- [x] per-track MONO/POLY
- [x] orange FM-1 UI skin
- [x] B-Boy Edition startup animation
- [x] repository hygiene / resource-budget checkpoint
- [ ] zero-crossing snap
- [ ] slice reverse / loop playback controls
- [ ] project save/load

## Phase 2 — sequencing

**v0.3.0 Playable Groovebox Checkpoint:** sequencing workflow locked as an important usability baseline.

- [x] 3 simultaneous sampler sequence tracks
- [x] independent 1–64-step track lengths
- [x] per-step chop editing
- [x] live record / overdub
- [x] nearest-step record quantise
- [x] FREE live timing at 96 PPQN
- [x] destructive post-record quantise to current swung grid
- [x] independent per-track 1/8 / 1/16 / 1/32 / triplet grids
- [x] independent per-track 50–75% swing
- [x] procedural click track
- [x] global PLAY/STOP transport across pages
- [x] per-step velocity
- [x] per-track mute
- [x] FM synth sequence track (v0.5 desktop integration)
- [ ] pattern chain / song mode

## Phase 2.5 — FM synth integration

- [x] HOME split between SAMPLER and SYNTH
- [x] procedural graffiti / futurist-80s visual identities
- [x] playable 6-op / 32-algorithm / 12-voice desktop FM preview core
- [x] operator / envelope / LFO editing surfaces
- [x] fourth sequencer lane for FM notes
- [x] POLY / MONO / CHORD / ARP synth performance modes
- [x] USER chord capture and one-finger chord arpeggiation
- [x] polyphonic FM sequence events (up to 6 notes)
- [x] FM event gate storage + chord-safe quantize
- [x] global A/B/C/FM REC / OVR / WAIT workflow with automatic first-pass REC→OVR
- [x] global sequence count-in OFF / 1 BAR / 2 BAR
- [x] independent click subdivision (1/4 / 1/8 / 1/16 / triplets)
- [ ] source-level fixed-point/msfa engine integration for hardware target
- [ ] DX7 128-byte voice pack/unpack fidelity
- [ ] DX7 SysEx bank import/export
- [ ] pitch bend / mod wheel / sustain integration
- [x] basic sequencer note gate length (shared per FM chord event)
- [x] live ARP print to tick-resolution FM events
- [x] per-event gate editing from FM SEQ (ARP 10–200%; step phrases up to 6400%)
- [x] SEQ round-trip navigation to last SAMPLER/SYNTH working page
- [x] live ARP print monitor de-duplication on later passes

**v0.5.x locked at v0.5.4.** New structural pages/engines move to the 0.6.x series.

## Phase 2.6 — 0.6.x groovebox structure

- [x] Mixer page with immediate A/B/C/FM/DR level control
- [x] Drum page with compact 16-one-shot prototype kit
- [x] fifth DR instrument lane with 16 independent polyphonic pad-trigger sequencers
- [x] per-pad DR grid/swing with simultaneous trigger stacking
- [x] shared 1–4-bar DR pattern duration + per-pad APPLY Q
- [x] hi-hat choke-group support in portable sampler slices
- [x] reserve per-channel FX send state for future shared effects
- [x] mixer FX-send control surface + shared delay / lo-fi DSP
- [x] per-track filter / compressor / kick-triggered duck + master compressor
- [x] keep FX3 reserved for hardware-budget-driven expansion
- [ ] replace local prototype drum audio with cleared/licence-free factory hits
- [ ] project save/load now that the expanded session structure is settled

## Phase 2.7 — v0.7.x workflow + performance utilities

- [x] single-level pattern-focused sequencer Undo
- [x] long-press SEL gesture for Undo
- [x] portable A/B/C/FM HALF / DOUBLE pattern transforms
- [x] FM printed-ARP tick events follow HALF / DOUBLE
- [x] whole-pattern DR HALF / DOUBLE across all 16 pad lanes
- [ ] **FM816 bug fix — drum BAR resize / HALF→DOUBLE invariants:** retain chronological, in-range trigger timestamps on every pad; pre-SAVE musical validation must prevent unrestorable `FLASH SAVED` projects (see Beta144 report)
- [ ] **FM816 playback bug/feature — sounds overlap bar boundaries:** a sample/drum voice triggered near the end of a bar must continue sounding naturally into the next bar and across the pattern wrap, without premature retrigger/voice cut. Keep the trigger's event tick inside the sequence loop (`tick < bars × 384`); playback tail duration is independent of event timestamp. Preserve polyphony, choke/mute and voice-stealing rules. Test one-shot, chopped sampler and drum cases, last step → first step, consecutive overlapping hits and save/load across power cycles
- [x] long-press GLO SEQ TOOLS overlay
- [x] one-touch A/B/C/FM/DR mixer performance mutes on the first five white keys
- [x] pre-send mute behaviour with existing delay tails preserved
- [x] page-input ownership audit to block hidden edit fall-through
- [x] global FX shortcut: FX1 → FX2 → exact return page/view outside SEQ
- [x] project save/load — versioned desktop state file with source-audio references
- [x] true held-note FM phrase recording (key-down start + key-up duration)

## Phase 3 — resampling and character

- [ ] internal resampling/bounce
- [x] compact filter / compression / delay / lo-fi toolkit (desktop mixer integration)
- [ ] character sample-rate modes
- [ ] hardware-oriented compressed sample-bank format
- [ ] desktop export/transfer tool for that format

## Phase 4 — FM-1 hardware

- [ ] validate exact recovery/unbrick process
- [ ] measure target heap/RAM headroom with stock/reference firmware
- [ ] establish safe flash regions for replacement sample storage
- [ ] benchmark sample voice pool against FM synthesis and FX
- [ ] map USB audio/MIDI routes needed for record/transfer
- [ ] port musical state + sampler DSP
- [ ] only then produce a flashable B-Boy Edition package
