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


## v0.3.3 — MAN Rehearsal / Cue

Existing manual chops become non-destructive rehearsal start points while REC remains armed.


## v0.4.0 — Transport & Groove

Moves the protected groovebox workflow onto a 96-PPQN transport with selectable grids, swing, FREE/QNTZ/CURR live recording, destructive post-record quantize and a procedural click. This is the timing foundation intended to support the future FM/DX7 sequence layer.


## v0.4.1 — Global Transport

Makes PLAY/STOP hardware-wide instead of page-dependent. PLAY always starts the shared 96-PPQN transport from zero; STOP halts the transport/click and silences sequencer voices plus any active edit audition. Keybed audition and MAN rehearsal remain independent.


## v0.4.2 — Per-Track Groove Grids

Moves grid resolution and swing from global sequencer state into each A/B/C sequence track while keeping BPM, 96-PPQN transport, click and PLAY/STOP global. Live QNTZ and APPLY Q now use the active track's own groove definition. FREE-recorded events also retain their raw transport tick so changing grid/swing before APPLY Q does not silently reinterpret the performance.


## v0.5.0 — Dual-Personality Groovebox

HOME becomes the structural split between SAMPLER and SYNTH while preserving one shared transport/sequencer underneath. The first playable FM layer adds a dedicated fourth sequence lane, six-operator/32-algorithm synth editing and deliberately contrasting graffiti vs futurist-80s visual identities. This milestone validates the combined-instrument workflow; bit-exact stock-FM engine fidelity remains a later hardware/source-integration task.


## v0.5.1 — Synth Performance + Poly Sequencing

Turns the former ARP placeholder into the synth performance area: POLY, one-finger CHORD and clocked ARP modes, user-chord capture, multiple arp patterns/rates and gate. The FM sequencer lane now stores up to six actual MIDI pitches per event, allowing recorded chord progressions while keeping A/B/C sampler event semantics untouched. Chord events remain one timing object for FREE/QNTZ/APPLY-Q so their internal voicing cannot be pulled apart by quantization.

## v0.5.2 — Record Workflow

Adds last-note-priority MONO performance plus a global sequencer recording workflow for A/B/C/FM: REC for a fresh first pass, OVR for nondestructive lane-level overdub, and WAIT for first-key/chop transport start. REC automatically becomes OVR after the armed lane's first pattern cycle. REC/OVR gain optional 1- or 2-bar count-in on every lane, while the procedural click now has independently selectable 1/4, 1/8, 1/16 and triplet subdivisions with hierarchical accents. Record action remains separate from QNTZ/FREE/CURR timing.


## v0.5.3 — Arp Print + Note Length

Completes the first-pass FM performance-to-sequencer workflow. Live ARP recording now captures the generated note stream itself at exact 96-PPQN arp ticks rather than storing only the held source chord/root. A dedicated fixed-capacity tick lane preserves fast and triplet arp divisions independently of the FM step grid. FM NOTE EDIT adds chronological event selection plus per-event 10–200% gate editing, allowing staccato, overlap and legato phrasing without moving note starts. WAIT+ARP starts with a printed tick-zero note, while REC/OVR/count-in behaviour from v0.5.2 remains unchanged.


## v0.5.4 — Workflow Lock ⭐

Final v0.5-series polish checkpoint before 0.6.x. SEQ becomes a reversible navigation shortcut: entering it remembers the current working page independently for SAMPLER/SYNTH, and pressing SEQ again returns directly to that page. Live FM ARP printing also gains monitor de-duplication on arp clock edges, preventing the stored second-pass event and live generated note from sounding together while recording/overdubbing. Deliberate >100% gate overlaps remain valid sequence behaviour. The v0.5.x feature set is considered complete here; larger HOME/Mixer/Drum structure belongs to 0.6.x.


## v0.6.0 — Drum + Mixer ⭐

Expands the locked v0.5.4 workflow into a five-lane groovebox. HOME becomes a four-way SAMPLER / SYNTH / DRUM / MIXER launcher. DRUM is a dedicated 16-one-shot instrument with its own independent fifth sequence lane, shared REC/OVR/WAIT/count-in/groove workflow, per-pad level/tune/start/end controls and hi-hat choke groups. MIXER provides immediate one-screen A/B/C/FM/DR level control while reserving lightweight per-channel send state for future shared effects. The prototype drum WAVs are deliberately local-only and Git-ignored until distributable factory sounds are chosen.

## v0.6.1 — Poly Drum Sequencer ⭐

Corrects the v0.6.0 DR lane from one-hit-per-step sequencing to a proper drum-machine model. DR remains one top-level instrument, but internally each of its 16 pads owns an independent fixed-capacity trigger lane. Pad lanes share the same 1–4-bar pattern duration and global 96-PPQN transport while keeping their own grid and swing, so kick, hat, shaker and snare can stack on the same tick or run at different subdivisions. REC/OVR/WAIT, count-in and QNTZ/FREE/CURR stay global workflow concepts; APPLY Q on DR operates on the selected pad lane.


## v0.6.2 — Mixer FX + Dynamics ⭐

Promotes MIXER from level balancing into the shared sound-shaping hub. A/B/C/FM/DR gain lightweight filter, compressor and kick-triggered duck macros plus shared FX1 delay and FX2 lo-fi sends. A master compressor sits after shared returns. Dedicated reverb is intentionally omitted in favour of ROOM/SLAP/tempo-delay modes and lower RAM pressure. FX3 remains reserved for a later hardware-budget decision rather than being filled for feature-count reasons.


## v0.6.3 — HOME Input Safety ⭐

Makes HOME a strict navigation state instead of merely a visual overlay on the last active instrument. SELECT/SEL, MASTER and global PLAY/STOP remain live; parameter knobs, octave controls and instrument edit/function buttons are swallowed while HOME is open. This prevents hidden changes to sampler trim/chops, drum-pad parameters, mixer FX/dynamics or other last-used state while choosing the next top-level area.


## v0.7.0 — Sequencer Tools & Undo ⭐

Adds a low-cost pattern workflow layer to the locked groovebox structure. Long-press SEL provides one level of sequencer Undo for destructive musical actions, while long-press GLO opens portable HALF/DOUBLE tools. A/B/C/FM transforms respect the 64-step ceiling and keep FM printed-ARP events aligned; DR transforms all 16 pad lanes together across its 1/2/4-bar structure. Odd-length HALF operations are refused rather than rounded. The feature changes metadata only and does not duplicate sample audio or add DSP load.

## v0.7.1 — Mixer Performance Mutes + Input Safety ⭐

Turns the MIXER keybed into a direct five-channel performance surface: the first five white keys toggle A/B/C/FM/DR mute with one press. Mute is applied before the shared sends, so muted sources stop feeding dry/delay/lo-fi while existing delay tails decay naturally. The same build audits page ownership and removes hidden control fall-through from sampler utility pages and synth pages that do not visibly own main-operator controls. MASTER, global PLAY/STOP and explicit navigation remain intentionally global.


## v0.7.2 — Assignable Duck Source ⭐

Makes the existing sidechain-style DUCK routing performance-configurable without adding another page or DSP block. On the MIXER DUCK layer, PRESETS selects Drum Pad 01–16 as the trigger source. The source is stored in portable MixerFx state and is honoured by both live drum hits and sequenced drum playback. Resource cost is effectively negligible.


## v0.7.3 — Quick FX Return ⭐

Repurposes the mostly-placeholder FX button into a hardware-style temporary performance route. Outside SEQ, FX now cycles FX1 DELAY SEND → FX2 LOFI SEND → exact return page/view, including the prior mixer strip when the trip began inside MIXER. SEQ keeps FX=APPLY Q. The shortcut changes only UI routing/state and leaves the shared FX engine, transport and synth performance running underneath.


## v0.7.4 — Performance Control Refinement ⭐

Moves SYNTH PERFORMANCE arp-pattern selection from SELECT to PRESETS and gives the shared duck envelope a real adjustable attack stage. FX MASTER uses PRESETS for duck attack and ALGORITHM for duck release, with musical defaults of 10 ms / 120 ms. The change adds only tiny envelope state and no audio buffer; existing quick-FX, mute, assignable duck-source and sequencer-tool workflows are preserved.


## v0.7.5 — Drum Performance Mutes / Version 7 Complete ⭐

Closes the v0.7 workflow series with a live drum-arrangement surface. OCT+ on DRUM toggles PAD MUTE mode; while active, the first 16 playable keys toggle the 16 independent drum sequencer lanes mute/live instead of auditioning them. Mutes are non-destructive, do not cut existing tails, and are stored in the portable drum lane state so HALF/DOUBLE and recording clears preserve the performance mix. This completes the Version 7 performance/navigation pass.

## v0.8.0 — Phrase Recording + Project Persistence ⭐

Closes the two remaining core workflow gaps. Live non-ARP FM recording now captures real key-held duration: QNTZ/FREE/CURR determine the event start, while release determines phrase length. Step-event gate storage expands to 10–6400% without increasing the event footprint; printed ARP articulation remains 10–200%. SAVE is activated as a project command: tap writes the versioned default `.fm1p` slot and hold reloads it, restoring sequencer/drum, FM, mixer/FX and sampler edit state plus desktop sample-source references.


## v0.9.2 — Hardware Beta 1: First Sound ⭐

Builds directly on the hardware-proven Beta 0.1 recovery shell and crosses the next boundary: native sound generated by B-Boy code on the FM-1 itself. A deliberately conservative, foreground-polled ALNK0/I2S path drives the external codec, the 27-key F3..G5 keybed selects a low-level test tone and the physical MASTER pot scales it in software. Recovery remains available before and during normal operation, and the production FM/sampler/sequencer/DSP engine is still intentionally deferred until this codec path is heard and validated on the real unit.


## v0.9.4 — Hardware Beta 2.2: Four-Voice Polyphony Proof ⭐

**Status:** source candidate ready for build/review.

- Beta 2.1 physically passed: release click removed, rapid retrigger clean, one-voice `FMUS` ~366 us.
- Expands the same fixed six-op patch to four independent voices.
- Free/release/oldest deterministic voice allocation and voice stealing.
- `VPEK` + per-phrase `FMUS` create a real 1–4 voice hardware scaling measurement.
- Beta 2.1 LCD/audio guard and all recovery paths remain unchanged.
- Package identity `FM-1_822`.

## v0.9.3-r1 — Hardware Beta 2.1: Release De-click ⭐

**Status:** physically passed on the FM-1.

- Beta 2 native six-op FM voice physically proven on the FM-1.
- Real-hardware release test found an immediate pitch-dependent double click; short notes were worst.
- Source confirms note-off preserves phase and current envelope level.
- Beta 2.1 gates live LCD redraw while any FM operator envelope is active, preventing polled display DMA waits from starving foreground audio at note-off.
- Package identity `FM-1_821`; recovery architecture unchanged.

## v0.9.3 — Hardware Beta 2: First Native 6-Op FM Voice ⭐

Moves the hardware build from a triangle-wave codec proof to the first genuine B-Boy synth voice. One monophonic six-operator sine-FM voice runs natively on the AC791N using two three-operator stacks, fixed four-stage envelopes and last-note priority across all 27 keys. An `FMUS` peak-render-time readout measures the real CPU cost of each 256-frame audio half before polyphony is attempted. The exact msfa/DX7 patch model, algorithms, SysEx and polyphony remain deliberately deferred until this timing checkpoint is measured on the real unit.
