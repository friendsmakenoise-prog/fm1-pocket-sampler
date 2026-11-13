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


## Owner Mac Beta141 link report (13 November 2026)

The owner supplied `Beta141_Narrow_Home_Link_Review.json`; this file is
an **FM816 local Mac JieLi link report**, not an on-device test.
The report claims `MAC JIELI LINK PASS; NARROW HOME REVIEW ONLY;
NOT FLASH APPROVED`, with `flash_approved=false`,
`device_access=false` and `physical_writes=false`. It states all
15 protected functions remain source-identical. We independently
checked the numerical fields and that the code/RAM/code-gap deltas
are internally consistent with the previous owner verified Beta138
combined report.

| Metric | Beta138 combined | Beta141 narrow transport | Difference |
| --- | ---: | ---: | ---: |
| Native linked app | 344,784 B | **345,184 B** | **+400 B** |
| Free linked static RAM | 11,184 B | **11,152 B** | **−32 B** |
| App gap to drum bank | 7,184 B | **6,784 B** | **−400 B** |
| Linked .text | 334,928 B | **335,328 B** | **+400 B** |
| Linked .bss | 86,752 B | **86,784 B** | **+32 B** |
| Double RGB565 LCD buffers | 15,360 B | **15,360 B** | unchanged |

Above the 4 KiB code-bank reserve, Beta141 has **2,688 B**
of remaining app growth; above the 3 KiB static RAM reserve
it has **8,080 B** remaining. Compared with original FM816, it
still saves **7,648 B static RAM**, but the narrower DMA mechanism
**does not recover additional static RAM**.

The report's linked native SHA256
`34d6a1e62f03dc37116edf0df6711e76c2cdbfdfa2b87d5424dda49c1b1f2aa6`,
source SHA256
`483343d482067cee1bd399f0cb724dbb65b1f169acd43389ab2873f38d66cd1b`,
and B138 parent SHA256
`220c3ce6dba6512e12baaca9151b623ff9d8ceec1ccd805119b1bca84576ac14`
are now **pinned** in an independent B142 audit. Because the
user supplied the **JSON alone, not the binary or generated C**, the
reviewer has **not independently confirmed the bytes of Beta141
BIN/ELF/C from that upload**; B142 will check them against those
pinned hashes on the owner's Mac.

### Exact ABI verification, separate from the M-VAVE V14 reference

The project uses the external pinned **Sloop FM1 HAL** at commit
`d691ba7b2d922f1a1f41a3622cffe29ce41c5506`, not M-VAVE's
V14 screen API. At that pinned commit, the exact
[`firmware/src/lcd.c`](https://github.com/isod89/sloop-fm1/blob/d691ba7b2d922f1a1f41a3622cffe29ce41c5506/firmware/src/lcd.c)
driver's `lcd_blit(x,y,w,h,px)` sets the ST7789
window `(x,y)..(x+w−1,y+h−1)`, then requests a
**w × h × 2-byte contiguous SPI1 DMA** transfer. The
[`fm1_lcd_hw.h`](https://github.com/isod89/sloop-fm1/blob/d691ba7b2d922f1a1f41a3622cffe29ce41c5506/firmware/hal/fm1_lcd_hw.h)
HAL manages the underlying SPI1 address and count registers.
This confirms **source-level support for x>0 and variable width**;
no inferred API rewriting is necessary. It does not prove real-time
DMA ownership, audio latency or visual correctness on the physical LCD.

An additional fail-closed script verifies **the exact local
Sloop Git commit, both original C file Git-blob SHA1s, their
rectangle/bus semantics, owner's Beta141 report plus the actual
local generated C, linked BIN and ELF**:

```bash
python3 scripts/beta142_fm816_lcd_contract_audit.py --review-only
```

This script is **read-only**, produces no firmware and does
not access the FM-1. No new JieLi link is needed.

### Engineering decision

Beta141 proves the narrower mechanism **can be compiled and linked**
without violating the established static RAM/code safety reserves.
It is **not** yet a net performance win: +400 B code and +32 B RAM
are spent to reduce pixel traffic on **only two infrequent Home
transport events**. Compared with future RAM/CPU aspirations,
that benefit is narrow. Keep Beta141 on the draft review branch.
Do **not** flash or broadly enable narrow rectangles until
LCD SPI pixel traffic, redraw latency, LED scan jitter and
audio DSP load have measured advantages on the device.
The existing proven Beta138 combined native build remains the
simpler rollback for an experimental UI trial, and original
FM816 remains the only owner-tested hardware baseline.
