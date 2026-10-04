# v0.5.2 — Global Record Workflow

This pass turns the v0.5.2 recording design into a true shared sequencer feature across **Sample A / B / C and FM**, while keeping the v0.5.1 chord/polyphonic FM workflow intact.

## Synth performance

- Added **MONO** alongside POLY / CHORD / ARP.
- MONO uses **last-note priority**: a newer held note takes over; releasing it returns to the most recently held earlier note.
- MONO is a performance/input behaviour only. The FM sequencer remains capable of polyphonic chord events.

## Global sequencer record modes

On **any SEQ lane**, repeated REC presses while transport is stopped cycle:

`OFF → REC → OVR → WAIT → OFF`

- **REC** — fresh first pass. Only the selected/armed lane is cleared, and only when recording actually begins. Nothing is erased merely by arming REC or during the count-in. At that lane's first complete pattern wrap, REC automatically becomes OVR.
- **OVR** — preserves the existing lane. On FM, newly performed notes/chords merge into the destination chord event. On Sample A/B/C, where the event model is one chop per step, only the touched destination step is replaced; every other step remains intact.
- **WAIT** — bypasses count-in. The first key/chop becomes step 01, clears only the armed lane, starts the shared transport and records immediately. The first pass then automatically becomes OVR at that lane's pattern wrap.
- While transport is already running, REC toggles a safe OVR punch-in/out on the currently selected sequence lane rather than performing a destructive clear.
- The recording lane is latched when a take begins, so changing the visible lane cannot redirect an in-progress destructive first pass.

Record action remains independent from `QNTZ / FREE / CURR` timing.

## Count-in + click subdivision

- Count-in is now available on **A / B / C / FM**: **OFF / 1 BAR / 2 BAR** for REC and OVR.
- WAIT intentionally bypasses count-in.
- Count-in uses the selected click subdivision and is audible even when the normal transport click is switched off.
- Click subdivision is global and independent from sequence grid/quantize:
  - 1/4
  - 1/8 (default)
  - 1/16
  - 1/8T
  - 1/16T
- Click accents use three levels: bar downbeat, quarter-note beat and lighter subdivision.

## Controls on any SEQ page

- **REC** — OFF / REC / OVR / WAIT
- **GLO** — count-in OFF / 1 BAR / 2 BAR
- **SELECT knob** — click subdivision
- **ARP** — click on/off
- **OCT-** — QNTZ / FREE / CURR timing mode

## Validation

Portable sampler, sequencer, FM synth, synth-performance and record-workflow tests pass. Desktop source also passes a C++17 syntax check against the Raylib 5.5 API surface used by the project. The macOS build remains the authoritative GUI/audio integration test.
