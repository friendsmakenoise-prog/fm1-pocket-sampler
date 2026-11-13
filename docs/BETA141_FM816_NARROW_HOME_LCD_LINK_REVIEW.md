# Beta141 — FM816 narrow Home transport LCD A/B link prototype

**Status 13 Nov 2026: source + host-tested prototype, NOT FLASH APPROVED.**
This is an isolated extension of the owner-verified Beta138 combined
MPC theme and 16-row double-buffer geometry. Existing sound/sample/
project/Companion backups and original known-good FM816 remain intact.

## Why begin here

The official M-VAVE [FM1 Open V14 display design](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/app/screen.c)
tracks horizontal dirty bounds per 16-row band. Instead of replacing
our whole renderer at once, Beta141 proves the first narrowly bounded
event with the existing FM816 API and SPI1/lcd_blit hardware.

Only our **new MPC Home PLAY/STOP caption** is permitted to request
a narrow update. In the Beta138 Home renderer the caption glyphs occupy
x188..211, y10..16. The reviewed rectangle is deliberately larger:
**x184..239 and y0..31** (two 16-row bands). There is no independent
vertical rectangle protocol; DMA still covers all 16 rows of each band.

All other dirty invalidations, including **full pages, Home selection,
sampler waveforms, marker moves, Bass/A/B/C/FM/drum sequencers, mixer,
FX, menu transitions and transport on other pages**, continue to use
the existing **full-width 240 × 16 transfer**.

### DMA payload comparison for this one redraw

| Action | Geometry | Pixel bytes |
| --- | --- | ---: |
| Original Beta138 Home START/STOP invalidation | 3 physical bands × 240 × 16 × 2 | 23,040 |
| B141 precisely bounded Home START/STOP | 2 physical bands × 56 × 16 × 2 | **3,584** |
| Difference for this isolated event | — | **−19,456 (84.4%)** |

These are geometry results only. Actual SPI command bytes, CPU
cost, transfer preparation cycles, screen latency and LED flicker
have not been physically measured. No additional **7.5 KiB static
RAM saving** is claimed: unlike adopting the manufacturer's
single buffer, we deliberately retain the two 16-row buffers.

## What was changed

Script:
`scripts/beta141_fm816_narrow_home_review.py`

The builder:
- Authenticates the physical FM816 native link/review report, generated
  C and owner-linked Beta138 **combined** source, app SHA-256, original
  sound/USB markers and static RAM/code reserve metadata. Current pinned
  combined native SHA256 is
  `220c3ce6dba6512e12baaca9151b623ff9d8ceec1ccd805119b1bca84576ac14`.
  If anything differs, **STOP**.
- Adds bounded per-band left/right dirty state (15 bands, small BSS),
  but leaves all existing legacy `bb903_mark(mask)` calls full-width.
  Only both Home-only branches of `bb430_seq_start` /
  `bb430_seq_stop` request the smaller bounds.
- Preserves a prepared transfer's range. When a newly dirty strip
  cancels a previously prepared strip, it conservatively re-marks
  **the whole 240px band**, preventing loss of an older wide redraw.
- First renders the **entire original full-width strip** using
  unchanged `bb903_render_strip`, then tightly packs only the
  requested horizontal part into the same prepared buffer. Packing
  moves data forward only to earlier addresses within the same
  buffer. A currently active DMA is still assigned the OTHER
  buffer, exactly as before.
- Submits `lcd_blit(x, y, width, 16, packed_buffer)` through the
  original SPI1 driver, with its unchanged ready check and
  `bb_audio_service()`. No HAL, LED, audio, USB, NOR or PWM logic
  was modified.
- Runs the same **15 protected-function source audit** as B138
  before generating any candidate C.

Tests:
`tests/beta124/test_beta141_fm816_narrow_home_review.py`
cover exact source anchors and failure on changed inputs, real host
**C** row-packing at x=0/239/full width/56px, dirty merge and
the strict review-only output protocol.

## Native Mac instructions — only after host CI passes

Your current checkout may be on the Companion 1.3.3 project-backup
branch. Keep uncommitted local edits rather than discarding them.

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm816-official-display-research
python3 -m unittest discover -s tests/beta124 -q
python3 scripts/beta141_fm816_narrow_home_review.py --source-only
python3 scripts/beta141_fm816_narrow_home_review.py --link-review
```

If the local branch already exists,
`git switch feature/fm816-official-display-research` then
`git pull --ff-only origin feature/fm816-official-display-research`
instead of `--track`. No forced resets.

A source-only result creates a C file and JSON under
`hardware/ac791n/build/beta141_fm816_narrow_home_review/`.
The optional native linker emits review-only BIN/ELF plus a
separately named JSON with native size deltas versus owner-linked
B138, unchanged 15,360-B LCD buffers, static RAM delta and app
gap to BBD1. All outputs are git-ignored; **NO FWSC**, USB,
physical flash or restore/transfer is generated.

The owner already provided Beta138's
`beta138_fm816_mpc_ui_review/combined/` directory on Mac;
it must remain locally present and match the recorded hashes.

If a STOP occurs, report the exact output rather than
weakening anchors or safeguards.

## Before any hardware trial

A successful native link will **not prove** correct LCD display,
button flicker, live audio, DMA timing, waveform/step redraw or
interrupt behaviour. Need separate LCD page-transition/
pending-DMA/dirty-cancellation analysis, timed scheduler
instrumentation and independent firmware package approval.
Keep the original FM816 as physical rollback. Timer5 LED IRQ
architecture research stays on separate PR #7 and must not
be silently merged with this experiment.

Source sharing: the manufacturer's GPLv3 implementation was
studied for strategy, not copied into our patch.

**Decision gate:** If native code/RAM reserves pass, use results
to decide whether making the Home tempo and footer smaller
updates is worth the extra program complexity. Do not generalize
the narrow path to waveform or sequencer display without proving
their rectangles separately.
