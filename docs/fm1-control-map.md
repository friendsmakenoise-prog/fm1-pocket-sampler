# FM-1 B-Boy Edition control map

The desktop simulator deliberately maps sampler and sequencer functions onto the physical controls available on the FM-1.

## Verified physical hardware map — 2026-10-07

Real-device Beta 0.1 testing confirms that the FM-1 has a **27-key F3..G5 keybed**. The 24-key figure elsewhere in this document refers to the sampler's maximum chop mapping, not the physical keyboard. All 27 keys responded and at least 12 simultaneous held keys were observed.

| Encoder index | Physical control |
|---:|---|
| 0 | SELECT |
| 1 | ALGORITHM |
| 2 | K1 |
| 3 | K2 |
| 4 | K3 |
| 5 | K4 |
| 6 | PRESETS |

| Button bit | Physical control |
|---:|---|
| `0001` | OCT- |
| `0002` | OCT+ |
| `0004` | FX |
| `0008` | SEL |
| `0010` | ENV |
| `0020` | LFO |
| `0040` | EDIT |
| `0080` | GLO |
| `0100` | HOME |
| `0200` | SAVE |
| `0400` | ARP |
| `0800` | SEQ |
| `1000` | PLAY/STOP |
| `2000` | REC |

The seven encoders are rotary-only; none has a push switch.


## Sampler / edit pages

| FM-1 control | Sampler function |
|---|---|
| MASTER | Main output volume |
| SELECT | Toggle MASTER TRIM / CHOP EDIT |
| PRESETS | 8 / 16 / 24 / MAN chop mode |
| ALGORITHM | Waveform zoom, auto-centred on current edit focus |
| OCT- | LINK CHOPS toggle; defaults ON |
| OCT+ | MONO/POLY toggle for current Sample A/B/C track |
| PLAY/STOP | Global transport on every page; STOP silences transport + active auditions |
| REC | Arm/disarm sequential manual punch chopping |

### MASTER TRIM

| Knob | Function |
|---|---|
| K1 | Master sample start |
| K2 | Master sample end |
| K3 | Master tune |
| K4 | Current Sample A/B/C track level |

The first five white keys become PRE / GATE / 1SHOT / LOOP / TAIL audition functions.

### CHOP EDIT

| Knob | Function |
|---|---|
| K1 | Selected chop start |
| K2 | Selected chop end |
| K3 | Selected chop tune |
| K4 | Selected chop level |

With LINK CHOPS enabled, an internal chop boundary is shared by the two neighbouring chops.

## HOME + performance areas — v0.6.x

### HOME

| FM-1 control | Function |
|---|---|
| SELECT | Highlight SAMPLER / SYNTH / DRUM / MIXER |
| SEL | Enter highlighted area |
| HOME | Return to the four-way HOME menu |
| PLAY/STOP | Global transport remains available |
| MASTER | Global output level remains available |
| K1–K4 / PRESETS / ALGORITHM / OCT± / edit/function buttons | Safe/inactive on HOME; they cannot change the previously active instrument |

### SYNTH main page

| FM-1 control | Synth function |
|---|---|
| PRESETS | Starter FM patch |
| ALGORITHM | Algorithm 1–32 |
| SELECT | Select OP1–OP6 |
| SEL | Advance OP1–OP6 |
| K1 | Selected operator level |
| K2 | Selected operator coarse ratio |
| K3 | Selected operator fine ratio |
| K4 | Selected operator detune |
| OCT- / OCT+ | Synth octave down/up |
| ENV | Selected-operator four-stage envelope |
| LFO | LFO rate/depth, feedback, synth level |
| GLO | Synth global / voice mode; SEL toggles MONO/POLY |
| SEQ | Enter dedicated FM lane; press again from SEQ to return to the previous SYNTH page |
| PLAY/STOP | Global transport / panic |

The v0.5 desktop synth is a playable DX7-style integration core, not yet a bit-exact copy of the stock fixed-point FM-1 engine.


### SYNTH PERFORMANCE / ARP page — v0.7.4

| FM-1 control | Function |
|---|---|
| K1 | POLY / MONO / CHORD / ARP performance mode |
| K2 | Chord shape: SINGLE / MAJOR / MINOR / 7 / MAJ7 / MIN7 / SUS2 / SUS4 / OCT / USER |
| K3 | Arp rate: 1/8 / 1/16 / 1/32 / 1/8T / 1/16T |
| K4 | Gate 10–100% |
| PRESETS | Arp pattern: UP / DOWN / UPDN / RND |
| SEL | Capture USER chord from 2–6 held notes |
| ARP | Open this performance page outside SEQ |

ARP uses global BPM and the same 96-PPQN timing base. With transport running it phase-locks to the master clock; while stopped it can run from a local clock at the same BPM. Selecting a chord shape in ARP mode expands each held root before the arp chooses notes, enabling one-finger chord arpeggiation. During live FM recording the generated arp stream is now printed as actual tick-resolution note events at the selected arp rate. MONO is a live last-note-priority performance mode: releasing the newest note returns to the most recently held earlier note, while the FM sequencer itself remains capable of polyphonic chord events.

### Polyphonic FM sequencing — v0.5.4

Normal FM step events can contain up to **6 absolute MIDI notes** with shared velocity, gate and timing. Printed ARP notes use a separate fixed-capacity tick-resolution lane so their rhythmic division is independent of the visible step grid. In POLY step-entry, repeated key presses on one selected step add/toggle notes. In CHORD mode, pressing one root writes the expanded chord pitches into the event. Live FM OVR merges notes that land on the same destination step. REC begins from a cleared FM lane and automatically switches to OVR after its first complete FM-pattern loop. WAIT clears at the moment the first key/chord is played and starts the shared transport. In POLY/MONO/CHORD that first gesture becomes the opening step event; in ARP the first generated arp note is printed at tick zero. APPLY Q moves the whole poly event together rather than quantizing chord tones independently. Sampler A/B/C remain one-chop-per-step, so OVR replaces only the touched sampler step.

### DRUM page — v0.7.5

| FM-1 control | Drum function |
|---|---|
| first 16 keys | Normal: trigger pads 01–16. PAD MUTE mode: toggle sequencer lane mute/live for pads 01–16 |
| OCT+ | Toggle PAD MUTE performance mode on/off |
| SELECT | Select pad without triggering |
| K1 | Selected pad level |
| K2 | Selected pad tune |
| K3 | Selected pad start |
| K4 | Selected pad end |
| SEQ | Enter dedicated DR lane; press again from SEQ to return to DRUM |
| PLAY/STOP | Global transport / panic |

Pads 06/07/08 share choke group 1 for closed/open-hat behaviour. PAD MUTE is non-destructive and affects sequencer triggers only: muted lanes keep their events, existing tails continue, and manual audition works normally once PAD MUTE mode is exited. Sequencer Undo preserves the current live mute mix. The local `BB-01 PROTOTYPE` WAVs are development-only and are ignored by Git.

### MIXER page — v0.7.4

The five-channel layers always map **K1 / K2 / K3 / K4 / SELECT** to **A / B / C / FM / DR**.

| Control | Mixer function |
|---|---|
| first 5 white keys | Toggle performance mute for A / B / C / FM / DR |
| EDIT | Cycle LEVEL → FILTER → COMP → DUCK → LEVEL |
| PRESETS (DUCK layer) | Select duck trigger source: Drum Pad 01–16 |
| FX | Temporary shortcut: FX1 DELAY SEND → FX2 LOFI SEND → return to exact previous page/view |
| GLO | Open FX MASTER page |
| PRESETS (FX MASTER) | Duck attack, 0–250 ms; default 10 ms |
| ALGORITHM (FX MASTER) | Duck release, 40–1200 ms; default 120 ms |
| K1/K2/K3/K4 | Current-layer value for A/B/C/FM |
| SELECT | Current-layer value for DR; unused on FX MASTER |
| MASTER | Final output level |
| PLAY/STOP | Global transport remains available |

Outside SEQ, the FX shortcut remembers the exact instrument/page (and mixer strip when relevant), so e.g. SYNTH ENV → FX1 → FX2 → SYNTH ENV. On SEQ, FX remains APPLY Q. The retired generic Sampler/Synth FX placeholder is no longer part of normal navigation.

FILTER is bipolar: left = low-pass, centre = open, right = high-pass. DUCK is event-driven from the Drum Pad 01–16 source selected with PRESETS on the DUCK layer. On FX MASTER, PRESETS sets duck attack, ALGORITHM sets duck release, K1 chooses ROOM/SLAP/synced delay time, K2 delay feedback, K3 lo-fi character and K4 master compression. Duck timing defaults to 10 ms attack / 120 ms release. FX3 state is reserved but intentionally has no processor yet. Performance mute is pre-send: muting a source removes its dry signal and stops new delay/lo-fi feed, but any delay tail already circulating is allowed to decay naturally.

### Page input ownership — v0.7.1

Controls that do not have a visible assignment on the current page are inert rather than falling through to the last-used edit surface. In particular:

- sampler FX/ENV/LFO/ARP/GLO utility pages cannot change trim/chop values or arm MAN capture behind the screen;
- synth FX/GLOBAL and other pages no longer inherit main-operator K/SELECT/PRESETS/ALGORITHM edits unless that page explicitly owns them;
- HOME keeps its v0.6.3 safe-navigation rule;
- MASTER and PLAY/STOP remain deliberately global;
- navigation buttons may still move to their named page, and the synth keybed remains playable across synth performance/edit pages;
- undocumented duplicate SEL actions were removed: LINK CHOPS belongs to OCT-, and drum triggering belongs to the pad keybed.

## SEQ page — v0.6.1

| FM-1 control | Sequencer function |
|---|---|
| PLAY/STOP | Global transport; starts/stops all sequence tracks from any page |
| SEQ | Toggle between SEQ and the last non-SEQ page for the current instrument |
| REC | Any sequence lane: cycle OFF / REC / OVR / WAIT while stopped; while playing, punch OVR on/off on the selected lane |
| PRESETS | A/B/C/FM active-track grid; on DR, grid for the currently selected drum pad: 1/8 / 1/16 / 1/32 / 1/8T / 1/16T |
| ALGORITHM | A/B/C/FM active-track swing; on DR, selected-pad swing 50–75% on straight grids |
| K1 | A/B/C/FM: active track length, 1–64 steps. DR: shared drum-pattern length, 1–4 bars |
| K2 | Step edit cursor; on DR, step cursor for the selected pad lane; in FM NOTE EDIT, chronological FM event cursor |
| K3 | Global tempo, 40–240 BPM |
| K4 | Event velocity; in FM NOTE EDIT, ARP gate 10–200% or step-phrase length 10–6400% |
| OCT- | Cycle QNTZ / FREE / CURR live-record timing |
| OCT+ | Mute/unmute active sequence track |
| FX | APPLY Q to active track (SEQ context) |
| ARP | Click on/off (SEQ context) |
| SELECT | Click subdivision: 1/4 / 1/8 / 1/16 / 1/8T / 1/16T |
| GLO (SEQ) | Count-in OFF / 1 BAR / 2 BAR; WAIT intentionally ignores count-in |
| EDIT (FM SEQ) | Toggle normal step edit / NOTE EDIT |
| SEL tap | Clear selected step |
| SEL hold | Undo last protected sequence edit |
| final 3 keys | SAMPLER mode: select A/B/C; SYNTH uses FM automatically; DRUM uses DR automatically |
| first 24 keys | Place/audition chop or FM note; DRUM uses the first 16 keys as pads; during REC+PLAY, record the active lane |

A/B/C/FM/DR share one **96 PPQN** clock, BPM, global PLAY/STOP and click. A/B/C/FM retain independent 1–64-step track length/grid/swing. DR is internally sixteen pad lanes: all pads share a 1–4-bar DR pattern duration, while each pad owns its own grid and swing. This allows multiple pads to fire on the same tick and allows, for example, an 1/8 kick lane under an 1/16 or 1/32 hi-hat lane. APPLY Q on DR affects only the currently selected pad lane. FREE drum hits retain their exact master-clock tick until that pad is quantized.


FM ARP recording is intentionally **arp-clocked**: generated notes are stored at their actual 96-PPQN arp ticks rather than being forced onto the currently displayed FM grid. While a held live ARP is actively printing/overdubbing, an already stored printed event on that exact arp clock edge is not double-monitored underneath the live note; this prevents loop-boundary doubling on later passes without changing deliberate >100% gate overlaps during normal playback. The live ARP gate becomes the printed note's initial gate. NOTE EDIT keeps printed ARP events at 10–200%. Normal step events can extend to 6400%, and live FM recording writes actual key-held duration into those step events on release.

REC/OVR/WAIT is available on A/B/C/FM/DR and is independent from QNTZ/FREE/CURR. REC controls whether the armed top-level instrument lane is replaced for the first pass, OVR preserves existing material, and WAIT controls key-start. On DR, a fresh REC clears the whole drum pattern when the take begins, while OVR writes only into the pad lanes actually played; simultaneous pads therefore stack instead of replacing one another. QNTZ/FREE/CURR determines where directly performed sampler/FM/drum events land. **Printed ARP events are the deliberate exception:** because the arp is already clock-generated, its exact arp ticks are stored regardless of the visible FM grid or live-input timing mode. FM OVR merges chord tones for direct note/chord input.

The click is synthesized procedurally with a selectable subdivision (1/4, 1/8, 1/16, 1/8T or 1/16T). Beat 1 of each 4/4 bar is strongest, quarter-note beats receive a medium accent and intermediate subdivisions are lighter. Count-in uses the selected click subdivision even when the normal transport click is switched off.

## Desktop shortcuts

- F1 / F2 / F3 — select A / B / C
- Space on any page — global PLAY/STOP
- Backspace on SEQ page — clear selected step
- QWERTY chop map: `Z S X D C F V B H N J M | Q 2 W 3 E 4 R T 6 Y 7 U`

Mouse waveform editing and right-drag panning remain desktop development conveniences; the intended hardware workflow does not depend on them.


## v0.3.1 Sequential MAN punch

With MAN chop mode and REC armed, the playable keys become an ordered chop-capture strip. S01 is fixed to MASTER START and starts the audition pass if it is stopped. S02..S24 stamp successive chop starts at the current play position. Keys must be used in order so the physical keyboard always matches chop order. SEL (while MAN+REC is armed) and desktop Backspace undo the most recently stamped boundary.

MASTER TRIM K4 controls the current Sample A/B/C track level. CHOP EDIT K4 still controls only the selected chop level, so track and chop gain remain independent and multiplicative.


## v0.3.2 MAN capture feedback

While MAN+REC is armed, the display holds the full MASTER region in view. The red line is the live audition playhead; each accepted S02..S24 punch appears immediately as a labelled shared boundary. The screen shows the expected next key and current position. S01 always starts/restarts playback from MASTER START; restarting does not erase boundaries unless beginning a brand-new armed pass. SEL/Backspace removes the most recent boundary and steps the expected key backwards.


## v0.3.3 MAN rehearsal / cue

With MAN+REC armed, the next uncreated key still captures the next boundary. Any earlier, already-created chop key is non-destructive: it restarts playback from that chop and becomes the rehearsal cue point. For example, if S06 is next, S05 gives a one-chop run-up and S03 gives a longer groove run-up before S06 is punched. The current cue point is highlighted separately from the red next-capture key; SEL/Backspace still removes the latest boundary.


## v0.4.1 Global transport

PLAY/STOP is no longer context-sensitive. From any page, PLAY starts the shared 96-PPQN transport at tick zero and drives every sequenced sampler track plus the click when enabled. STOP resets the transport and immediately silences sequencer-triggered sample voices and any MASTER/MAN audition that is currently sounding. Individual audition remains on the keybed, so the transport button no longer doubles as a per-track preview control.


## v0.4.2 Per-track grid + swing

A/B/C/FM/DR do not share one quantize grid. PRESETS and ALGORITHM on the SEQ page edit only the currently selected sequence track. BPM, click and PLAY/STOP remain global. This allows combinations such as A=1/16 drums, B=1/8T chops and C=1/32 hi-hats without one track changing the timing basis of the others. APPLY Q and live QNTZ always reference the active track's own grid and swing.


### SEQ TOOLS / Undo (v0.7.0)

On any SEQ page:

| Control | Action |
|---|---|
| SEL tap | Existing clear-selected-step action |
| SEL hold | Undo the last protected sequence edit |
| GLO tap | Existing count-in OFF / 1 BAR / 2 BAR cycle |
| GLO hold | Open / close SEQ TOOLS |
| SELECT in SEQ TOOLS | Choose HALF or DOUBLE |
| SEL in SEQ TOOLS | Execute the selected transform |

DOUBLE duplicates the complete current pattern into its new second half. A/B/C/FM stop at 64 steps; DR operates on all 16 pad lanes together and can grow 1→2→4 bars. HALF keeps the first half and is allowed only when the current duration divides cleanly by two: even A/B/C/FM lengths and DR 4→2→1. FM printed-ARP tick events are transformed with the visible FM pattern. HALF/DOUBLE are immediately recoverable with long-press SEL.

### SAVE / LOAD — v0.8.0

- **Tap SAVE** — save the current project to the default project slot.
- **Hold SAVE** — load the default project slot.
- SAVE is a deliberate global project command rather than a page-owned edit control.
- Desktop projects store musical/parameter state plus A/B/C source-file references; the hardware target will map the same project concepts onto its compressed sample bank.
