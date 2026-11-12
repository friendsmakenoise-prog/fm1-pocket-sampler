<!-- FM816-CURRENT-STATUS -->
> **CURRENT OWNER-TESTED HARDWARE CHECKPOINT (2026-11-12): FM-1_816.**
> Physical one-pad drum swaps (including sequential swaps surviving power-cycle),
> A/B/C and DX7+Bass sound transfers, and saved-sound backup comparison have been
> demonstrated on the owner's FM-1. Companion **1.3.2 Quick Compare** returned
> no differences against the selected Main backup; its portable-profile verifier
> passed all file hashes, 16 drum WAVs and labels. **Cross-firmware portable restore
> is not yet proven**, and no new NOR sectors are authorised for general storage.
> For the latest engineering scope and limits, see
> [FM816 resource roadmap](docs/BETA134_FM816_RESOURCE_AND_CREATIVE_ROADMAP.md) and
> [Companion Quick Compare hardware handoff](docs/BETA132_FM816_QUICK_COMPARISON_HANDOFF.md).
> The older Beta 2.x and FM808 milestones elsewhere in this README are **historical**.

# FM-1 B-Boy Edition

> **Hardware status (v0.9.4):** Beta 2.1 is now physically proven: the six-op voice is clean, the release click is fixed and one voice renders at about 366 us peak against a ~5805 us half-buffer deadline. Beta 2.2 (`FM-1_822`) expands that exact proof engine to four voices so we can measure real polyphonic scaling before moving to the msfa/DX7 core. See `hardware/ac791n/README.md`.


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
- a dedicated **16-pad DRUM track** whose fifth instrument lane contains 16 independent trigger sequencers
- a top-level **MIXER** for immediate A/B/C/FM/DR level control
- resampling/destructive workflows planned to make the tight hardware budget part of the instrument

The Akai MPC-style chop workflow is a reference point, but the interface is being redesigned around the controls actually available on the FM-1.

> **Development flag — v0.3.0:** the Sequencer Foundation build is our first **Playable Groovebox Checkpoint**. Its A/B/C sequencing workflow is considered a protected baseline: future changes should preserve its speed and immediacy unless there is a clear usability win.

## Current milestone: v0.9.4 — Hardware Beta 2.2: Four-Voice Polyphony Proof

Beta 2.1 passed on the real AC791N: native six-op FM is stable, note release is clean after the LCD/audio guard, rapid retriggering produces no stuck notes and one active voice peaks around 366 us. Beta 2.2 keeps that exact audio/recovery baseline and expands the temporary fixed-patch engine to four independent voices.

Voice allocation is deterministic: free voice first, then an already-releasing voice, then the oldest active voice. `VPEK` records the phrase's peak active-voice count and `FMUS` resets at a clean phrase start so one-, two-, three- and four-note chords can be measured directly on the hardware. Live LCD redraw remains deferred until every voice envelope is OFF, preserving the Beta 2.1 de-click fix.

This is deliberately a scaling checkpoint, not yet the exact msfa/DX7 patch engine. The 32 DX7 algorithms, feedback, pitch EG/LFO, VCED/VMEM/SysEx and final 12-voice target remain staged after this test.

The hardware package is still built **from the user's official M-VAVE V15 `FM-1.fwsc`**. It retains the stock V15 app slot and full 344 KiB VM reservation; stock UBOOT/config, VM/BTIF/USR/key_mac regions, official `ota.bin`, and every non-`flash.bin` outer payload are retained. See `hardware/ac791n/README.md`.

The desktop functionality below remains the completed v0.8.0 feature set and `.fm1p` project format; v0.9.4 changes only the staged hardware target.

### v0.8.0 desktop feature freeze — Phrase Recording + Project Persistence

v0.8.0 closes the remaining core workflow gaps rather than adding another sound feature. **Normal FM live recording now captures how long the player actually holds a key/chord**: QNTZ/FREE/CURR still decide the note start, while key release writes the performed duration back into the event. Step-based FM events can therefore span up to the full 64-step pattern (10–6400% gate). Printed ARP events deliberately keep their separate 10–200% articulation range.

The physical **SAVE** control is now active. **Tap SAVE** writes the current project to the desktop default slot `~/Documents/FM1 Projects/FM1_Last_Project.fm1p`; **hold SAVE** reloads it. The project stores sequence/drum patterns and mutes, FM patch/performance state, mixer/FX/duck state, sampler chop/slice settings, tempo/click settings and the A/B/C sample-source paths. The desktop file references those source audio files rather than embedding large float audio; the eventual hardware project format can point at the native compressed sample bank instead.

The v0.7.5 drum performance-mute checkpoint and all Version 7 workflow features remain intact: single-level Undo, HALF/DOUBLE, mixer mutes, per-pad drum mutes, assignable duck source, Quick FX return, input-safety routing and the 10 ms / 120 ms default duck envelope.

### HOME / instrument split

HOME is navigation, not an audio-mode switch. Choosing SAMPLER, SYNTH, DRUM or MIXER changes which surface the controls address; audio and the global transport keep running underneath.

- turn **SELECT** to choose SAMPLER / SYNTH / DRUM / MIXER
- press **SEL** (or Enter in the desktop build) to enter the highlighted area
- **HOME** always returns to the four-way menu
- **PLAY/STOP** remains global even while HOME is open
- while HOME is open, **K1–K4 / PRESETS / ALGORITHM / OCT± / EDIT / FX / ENV / LFO / GLO / ARP / SEQ / REC** do not edit the previously active instrument
- v0.7.1 extends that ownership rule to utility pages: controls with no visible assignment on the current page are inert rather than editing hidden state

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
5. **PRESETS** chooses arp pattern (`UP`, `DOWN`, `UPDN`, `RND`), **K3** chooses arp rate and **K4** controls gate.
6. Press **SEQ** from SYNTH to edit the FM lane; press **SEQ again** to jump straight back to PERFORMANCE/ARP. In POLY, repeated keys on the selected step build/toggle a chord; MONO writes/replaces a single note; CHORD writes the expanded chord as actual MIDI notes. In ARP, live recording prints the generated arp notes themselves at the arp's own timing division.

## Drum quick start

1. Press **HOME**, choose **DRUM**, then press **SEL**.
2. The first 16 playable keys trigger the 16 one-shot pads.
3. Press **OCT+** to enter **PAD MUTE** mode. The same 16 keys now toggle the corresponding drum sequencer lanes mute/live; press OCT+ again to return to normal pad audition.
4. Pad mutes are performance-only: pattern events are not deleted, muted lanes simply stop producing new sequenced hits, and any sample/cymbal tail already playing is left to finish naturally.
5. **SELECT** chooses a pad without triggering it. **K1** edits pad level, **K2** tune, **K3** start and **K4** end.
6. Pads 06/07/08 are one hi-hat choke group, so a new hat closes the previous one.
7. Press **SEQ** for DR. Each pad is its own trigger lane: hit a drum key to focus/play that pad, **PRESETS** changes that pad's grid, **ALGORITHM** changes that pad's swing, **K1** sets the shared DR pattern length in bars, and **K2** moves through that pad's steps. Kick, hat, snare, shaker etc. can all fire on the same clock tick. Press **SEQ again** to return to DRUM.

## Mixer quick start

1. Press **HOME**, choose **MIXER**, then press **SEL**.
2. The first five white keys are immediate performance mutes for **A / B / C / FM / DR**. Tap once to mute; tap again to bring the channel back live.
3. On every five-channel mixer layer, **K1 / K2 / K3 / K4 / SELECT** address A / B / C / FM / DR respectively.
4. **EDIT** cycles `LEVEL → FILTER → COMP → DUCK → LEVEL`. FILTER is bipolar: left = LP, centre = OPEN, right = HP.
5. **FX** is a temporary performance shortcut: from any non-SEQ working page it opens `FX1 DELAY SEND → FX2 LOFI SEND → RETURN`, restoring the exact page/view you came from. A send at zero bypasses that processor when no tail remains.
6. **GLO** opens FX MASTER: PRESETS duck attack, ALGORITHM duck release, K1 delay mode, K2 delay feedback, K3 lo-fi character and K4 master compression.
7. On the **DUCK** layer, turn **PRESETS** to choose Drum Pad 01–16 as the sidechain source; duck depth remains independent for A/B/C/FM/DR.
8. Mixer mute is pre-send with a tiny de-click ramp: muted sources fade out over only a few milliseconds and stop feeding dry/delay/lo-fi, but delay tails already sounding are not chopped off.
9. The physical **MASTER** remains final output level. FX3 is reserved rather than consuming CPU/RAM simply because a third slot exists.

## Internal note data vs MIDI

The FM sequencer is **MIDI-compatible in the musical sense, but it is not storing a Standard MIDI File or raw MIDI message stream**. FM pitches are stored as 0–127 MIDI note numbers with velocity, 96-PPQN timing and gate/duration. A/B/C store chop/slice indices, while DR stores pad-lane trigger ticks and velocities. A/B/C/FM/DR are internal instrument tracks, not MIDI channel bytes. This keeps the project representation compact and lets it carry sampler/FX state that MIDI cannot describe; MIDI import/export or external channel mapping can be layered on later without changing the core event model.

## Project save / load

- **Tap SAVE** — write the current project to the desktop default slot.
- **Hold SAVE** — reload that slot. Loading stops transport first.
- Saved state includes sequence events, FM held-note durations, drum lane data/mutes, mixer mutes/FX/duck settings, FM patch/performance settings, tempo/click configuration and sampler chop/slice state.
- A/B/C audio itself is not duplicated into the `.fm1p` file in the desktop prototype; the project stores each loaded source path and reloads it. If a source file has moved, the rest of the project still loads and reports the missing source.

## Sequencer quick start

1. Load/chop samples on A, B and/or C as normal.
2. Press **SEQ**.
3. In SAMPLER, select A/B/C with the final three keys. SYNTH automatically edits FM; DRUM automatically edits DR.
4. Use **PRESETS** to choose the active lane's grid (`1/8`, `1/16`, `1/32`, `1/8T`, `1/16T`) and **ALGORITHM** for swing. On DR, these settings belong to the currently selected drum pad.
5. On A/B/C/FM, **K1** sets sequence length; on DR, **K1** sets the shared pattern length from 1–4 bars. **K2** chooses a step/event position. Drum pad lanes can therefore use different subdivisions inside the same bar structure.
6. For live recording, use **OCT-** to choose `QNTZ`, `FREE` or `CURR`, then press **REC** on any sequence lane to cycle `REC / OVR / WAIT`.
7. In `FREE`, performed timing is retained. Press **FX** on the SEQ page to **APPLY Q** afterwards; notes move to the nearest current swung grid and their old unquantized timing is removed.
8. Press **ARP** on the SEQ page to toggle the click track. Turn **SELECT** to choose click subdivision. Tap **GLO** to cycle count-in OFF / 1 BAR / 2 BAR. Tap **SEL** to clear the currently selected step; **hold SEL** to undo the last protected sequence edit. **Hold GLO** for SEQ TOOLS, turn SELECT to choose HALF/DOUBLE, then tap SEL to execute. On the FM lane, press **EDIT** for NOTE EDIT; K2 selects events and K4 changes their length. Printed ARP events remain 10–200%; phrase-recorded step events can extend to 6400% (the full 64-step pattern).

Sequencer controls:

- **PRESETS** — active track grid resolution: 1/8 / 1/16 / 1/32 / 1/8T / 1/16T
- **ALGORITHM** — active track swing, 50–75% (straight grids)
- **K1** — A/B/C/FM length (1–64 steps); DR shared pattern length (1–4 bars)
- **K2** — edit step; in FM NOTE EDIT, select recorded FM event
- **K3** — BPM
- **K4** — velocity; in FM NOTE EDIT, selected-event gate/length (ARP 10–200%, step phrases 10–6400%)
- **OCT-** — cycle `QNTZ` / `FREE` / `CURR` live-record timing
- **OCT+** — mute active sequence track
- **FX** — APPLY Q to the active sequence track
- **ARP** — click on/off while on SEQ
- **SELECT (SEQ)** — click subdivision: 1/4 / 1/8 / 1/16 / 1/8T / 1/16T
- **GLO (SEQ), tap** — count-in: OFF / 1 BAR / 2 BAR
- **GLO (SEQ), hold** — open/close SEQ TOOLS
- **SELECT (SEQ TOOLS)** — choose HALF / DOUBLE
- **SEL (SEQ TOOLS)** — execute selected pattern transform
- **EDIT (FM SEQ)** — toggle normal step edit / NOTE EDIT
- **SEL, tap** — clear selected step
- **SEL, hold** — single-level Undo for the last protected sequence edit
- **PLAY/STOP** — global transport from every page; STOP also silences active audition/sample voices
- **SEQ** — enter the current instrument's sequencer; press again to return to the last non-SEQ working page
- **REC (ANY SEQ)** — OFF → REC → OVR → WAIT; REC auto-switches to OVR after the armed lane's first loop

A/B/C/FM keep independent track lengths/grids/swing while BPM, PLAY/STOP and click remain global. DR is intentionally different: its 16 pad lanes share one 1–4-bar pattern duration, but **each pad has its own grid and swing**. A kick can therefore run at 1/8 while a closed hat runs at 1/16 or 1/32, with both landing together wherever their trigger ticks coincide.


### v0.7.0 sequencer tools / undo

- **DOUBLE** copies the complete current musical pattern into a second half. A/B/C/FM can double only when the result remains at or below 64 steps. FM printed-ARP tick events are duplicated with the visible step pattern. DR doubles the complete 16-pad pattern 1→2→4 bars.
- **HALF** keeps the first half and discards the second. A/B/C/FM require an even current length; DR supports 4→2→1 bars. A 3-bar DR pattern deliberately refuses HALF.
- **Undo** is one level deep and pattern-focused. It snapshots the affected lane/pattern before step entry/clear, APPLY Q, REC/OVR/WAIT and HALF/DOUBLE. Long-press SEL restores that snapshot. It is intentionally not a history of every parameter knob movement.
- HALF/DOUBLE change event metadata only; they do not duplicate sample audio.

**v0.4.1 transport rule:** PLAY/STOP means the same thing on HOME, EDIT, SEQ and future pages. PLAY starts A/B/C from tick zero; STOP halts the transport, click output, sequencer voices and any currently sounding edit audition. PRE/GATE/1SHOT/LOOP/TAIL and MAN rehearsal remain keybed-driven audition tools.

**v0.4.2 groove rule:** BPM/transport/click stay shared, but each sequence track owns its own grid and swing. Changing C to 1/32 for hi-hats no longer changes A or B. Live QNTZ and APPLY Q always use the active track's own grid/swing. FREE timing also retains its raw 96-PPQN performance tick, so changing a track's grid before APPLY Q does not move the performance prematurely.


### v0.5.2 global recording workflow

- `REC` — fresh first pass. Only the armed A/B/C/FM/DR lane is cleared when recording actually starts; after one complete loop of that lane the mode automatically becomes `OVR`.
- `OVR` — nondestructive at lane level. FM merges notes into chord events; sampler lanes replace only the touched destination step because they store one chop per step.
- `WAIT` — first key/chop becomes step 01 and starts the shared transport immediately; count-in is intentionally bypassed.
- `COUNT-IN` — OFF / 1 BAR / 2 BAR for REC and OVR, selected with GLO on any SEQ page.
- `CLICK DIV` — turn SELECT on any SEQ page for 1/4 / 1/8 / 1/16 / 1/8T / 1/16T. This is independent of the active track quantize grid.

### v0.5.3 arp print + note length

When SYNTH PERFORMANCE is in `ARP`, live FM recording no longer writes the source root/chord as the sequence event. Each generated arp note is printed at its exact 96-PPQN tick, using the arp rate as its rhythmic unit and the live arp gate as its starting note length. The printed stream is stored independently of the visible FM step grid, so a 1/32 arp does not collapse merely because the lane is currently displayed at 1/16.

On **FM SEQ**, press **EDIT** to enter NOTE EDIT. K2 walks through all active FM events in chronological order (normal step events plus printed arp events). K4 edits printed ARP articulation from 10–200%; normal step events can extend from 10–6400% so phrase-recorded notes can span the entire maximum pattern. Above 100% intentionally overlaps following rhythmic units. Press EDIT again to return to normal K2=STEP / K4=VEL operation.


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
- **PRESETS** — arp pattern
- **SEL** — capture USER chord from 2–6 currently held notes
- FM sequence steps can hold up to **6 notes**; quantize treats the chord as one timed event
- in ARP + live record, generated notes print at exact arp ticks rather than storing the source root/chord
- on FM SEQ, **EDIT** toggles NOTE EDIT; K2 selects events and K4 edits ARP articulation or long step-phrase duration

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
