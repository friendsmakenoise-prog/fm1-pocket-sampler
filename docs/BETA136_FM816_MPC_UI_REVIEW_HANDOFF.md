# Beta136 FM816 MPC GUI — source-only + independent native A/B experiments

**Experimental branch:** `feature/fm816-mpc-ui-review` (draft PR).
**Parent:** owner's known-good `feature/beta124-drum-swap`, physical FM-1_816.
**Status:** OFFLINE ONLY; NOT FLASH APPROVED. No firmware package or device transfer.

## What changes

This is a **UI investigation**, not a firmware update. The existing
FM816 hardware/Companion, all audio banks and sample editors remain
unchanged. Three isolated review variants are generated from the exact
existing Mac FM816 link-review C, with SHA-256 provenance checks:

- `theme`: high-contrast old-MPC-style scrolling Home list instead of
  five large cards. Displays unchanged five HOME destinations in their
  original index order; original encoder/SEL/navigation logic remains.
  Keeps BPM, play/stop and complete existing flash/RAM save/load and
  battery status footer; uses neutral secondary colours while retaining
  orange selection, red recording, green running transport and distinct
  sample start/end waveform accents. It changes no WAV, sequencer,
  mixer, FX, transfer, project or audio callbacks.
- `strip`: 16 rows instead of 24 per one of the **two** existing
  RGB565 nonblocking-DMA LCD buffers. Keep 240-pixel width and full
  240-row framebuffer coverage (15 strips instead of 10).
  Conservatively map the original 10-strip dirty flags to new
  physical strips by pixel intersection, including waveform/status
  internal raw-mask checks. This is an **experimental timing change**.
- `combined`: both. The three variants are measured separately, so
  savings and regressions are attributable.

## Expected (calculated, not yet measured) memory effect

| Variant | Buffer bytes | Potential static buffer saving |
| --- | ---: | ---: |
| FM816 / theme only | 23,040 | 0 |
| strip only / combined | 15,360 | 7,680 |

Actual linked native code/RAM, DMA behaviour, original waveform quality
and sequencer/LED consistency are **not yet proven**. Link reports compare
actual code bytes, free static RAM, code gap and ELF section sizes to
the independently verified original FM816. Limits remain **>=4,096 B
code-to-bank gap** and **>=3,072 B free static RAM**. A failed candidate
is STOP, not licence to weaken those limits.

## Mac procedure — review branch only

First keep the current owner-tested baseline files under
`hardware/ac791n/build/beta126_fm816_live_drum_review/`, created
earlier by `--link-review`, and ensure any personal changes are saved
outside the working tree.

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm816-mpc-ui-review

# Host-only regression suite; no hardware interaction
python3 -m unittest discover -s tests/beta124 -q

# Source-only dry run: generated C and report, no compiler or hardware
python3 scripts/beta136_fm816_mpc_review.py --source-only

# All three genuine native JieLi A/B links, still no firmware package or device
python3 scripts/beta136_fm816_mpc_review.py --link-review
```

If a branch with the same name already exists locally, use
`git switch feature/fm816-mpc-ui-review` after fetching; do not
force-reset or discard uncommitted work.

Output is under
`hardware/ac791n/build/beta136_fm816_mpc_ui_review/{theme,strip,combined}/`.
Per-variant sources end in `REVIEW_ONLY_DO_NOT_FLASH.c`, plus separately
named `*_Source_Review.json` and `*_Link_Review.json`. Native linker
artifacts are `.elf` and `.bin` in distinct variant directories.
**No `.fwsc` is built. Never run M-UPGRADE or a physical transfer.**

Return the three variant totals from the terminal. A failure such as
`STOP ... anchor missing`, RAM reserve exceeded, compile error or app
margin exceeded is useful debugging evidence; never bypass it.

## UI acceptance criteria before considering a flashable build

1. HOME: navigate all five pages, transport BPM, play/stop indicators,
   battery and FLASH SAVED / FLASH LOADED / LOAD FAILED messages remain.
2. SAMPLER: waveform peak rendering, start/end markers, manual chops,
   zoom and sequencer recordings remain; no additional audio stalls.
3. SEQUENCER: all five track lanes, 64-step navigation, recording,
   overdub, mute/solo logic and transport indicators are correct.
4. DRUMS: 16-pad playback, user sample names and installed bank intact.
5. FX/MIXER/SYNTH/BASS: render and musical function unchanged.
6. LCD: pixel dirty coverage, DMA-buffer ownership and no flicker,
   stalls or unsupported lcd_blit geometry.
7. Audible stress test: overlapping FM voices, 16 drums, ABC playback,
   bass, FX and record/transport while navigating; compare to FM816.
8. Only after independent firmware/package validation and explicit
   owner-controlled hardware trial may a new FWSC be proposed.

Known caution: 15 strips instead of 10 implies up to 50% more full
screen LCD transfer calls; the 7,680-B geometry saving is not a CPU
performance guarantee. No HAL alteration or bootloader/NOR recovery
procedure is authorised by this experiment.
