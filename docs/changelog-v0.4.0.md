# v0.4.0 — Transport & Groove

v0.4 keeps the protected v0.3.0 A/B/C sequencing workflow but replaces the fixed 1/16 timing assumption with a proper musical transport.

## Transport

- internal **96 PPQN** clock
- selectable sequence grid: **1/8, 1/16, 1/32, 1/8T, 1/16T**
- global **50–75% swing** on straight grids
- grid length remains 1–64 steps per A/B/C track, so changing resolution changes the musical duration of those steps
- BPM remains 40–240 and now drives the PPQN clock rather than a hard-coded 1/16 step duration

## Recording / quantize

- OCT- cycles three live-record timing modes:
  - **QNTZ** — snap immediately to the nearest current grid position, including swing
  - **FREE** — preserve performance timing at 96-PPQN resolution
  - **CURR** — write to the currently passing step
- FREE events show their signed tick offset in the sequence grid
- **FX while on SEQ = APPLY Q** for the active A/B/C track
- post-record APPLY Q is destructive to timing: FREE events move to the nearest current swung grid point and the old unquantized positions are cleared
- if two events quantize to the same step, the closest event wins and the UI reports the collision count
- already-quantized events continue to follow later swing changes dynamically

## Click

- **ARP while on SEQ = CLICK on/off**
- quarter-note procedural click, with a higher accent on beat 1 of each 4/4 bar
- click is synthesized rather than stored as sample audio

## Controls retained

- K1 length, K2 edit step, K3 BPM, K4 velocity
- OCT+ track mute
- SEL clear step
- PLAY/STOP shared transport
- REC live record/overdub
- final three keys select A/B/C

The FM synth sequence track remains the next major layer rather than being mixed into this transport change.
