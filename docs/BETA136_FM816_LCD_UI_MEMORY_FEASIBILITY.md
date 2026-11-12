# FM816: MPC-style LCD simplification and RAM feasibility (READ-ONLY)

**12 November 2026.** Owner Mac's actual JieLi ELF symbol report passed. No
firmware image, GUI renderer, HAL, flash/NOR, MIDI or hardware was modified
by this audit. Owner suggested a minimal old-MPC-like mono/limited-colour UI
and a text-list Home page instead of five large cards.

## Evidence from actual FM816 native link

- Native app: **345,424 B**; app-to-BBD1 gap: **6,544 B**; code margin
  beyond required 4,096 B gap: **2,448 B**.
- Static RAM remaining: **3,504 B**; margin beyond required 3,072 B
  RAM reserve: **432 B**.
- ELF sections: .text **335,568 B**, .ram_text **9,500 B**,
  .data **356 B**, .bss **94,432 B**.
- Named .bss symbol **bb903_strip: 23,040 B**.
- Named .text symbol **bb903_render_strip: 19,578 B**.
- **normal_loop: 18,836 B** is not disposable UI decoration; it dispatches
  audio, input, transport, periodic UI, other real-time tasks.
- Other large flash symbols include the preserved original drum fallback
  sounds (e.g. Crash 49,879 B, Ride 21,286 B), which are ROM data and not
  spare static RAM. They serve the original drum fallback and live
  replacement architecture; never remove them in a cosmetic UI change.

The historical, SHA-verified `FM793_verified_source.c` ancestor still
identifies the exact renderer lineage: `BB903_STRIP_H 24u`,
`BB903_STRIPS 10u`,
`uint16_t bb903_strip[2][240u * BB903_STRIP_H]`,
`DOUBLE 240X24 RGB565`, `NONBLOCKING LCD DMA`, deferred strip flush,
dirty region masks, watchdog/audio-service yielding during rendering,
`bb430_render_home`, and the dynamic sequencer/waveform renderers.
**The FM816 physical app source is derived via pinned transformations from
that ancestor,** and the actual current ELF symbol size matches
`2 * 240 * 24 * 2 = 23040`. Future source patches must still operate
on the actual generated FM816 C, not blindly replace the old FM793 file.

## What changing colours does and does not save

- Using only black, white, grey + status accents in the existing RGB565
  renderer **does not reduce the 2-byte-per-pixel buffer**. It is a
  usability/style choice. It may save program bytes only if entire
  drawing paths/assets are removed (requires measured A/B link).
- Replacing Home's five `bb430_box` cards with an indexed scrolling
  text list can simplify the UI and potentially code/CPU, but **will not
  directly shrink the fixed bb903_strip RAM allocation**.
- Lower-bit-depth palette storage needs a conversion path into the LCD's
  accepted format and may add latency, code, and scratch RAM; not the
  first experiment given current audio-stability constraints.

## Conservative first RAM experiment: preserve two RGB565 buffers

| Geometry | Strips for 240-row LCD | Two-buffer bytes | Potential static RAM saved | Dirty mask |
| --- | ---: | ---: | ---: | --- |
| 24 rows (FM816 current) | 10 | 23,040 | 0 | uint16 |
| **16 rows (first candidate)** | **15** | **15,360** | **7,680** | **uint16 sufficient** |
| 12 rows | 20 | 11,520 | 11,520 | uint32 required |
| 8 rows | 30 | 7,680 | 15,360 | uint32 required |

The first candidate is *not tested firmware*. If every other linked RAM
allocation stayed identical, the 16-row candidate could raise reported
free static RAM from 3,504 to **11,184 B** and above-reserve RAM margin
from 432 to **8,112 B**. These are geometry projections, not measured
firmware savings or available runtime DSP scratch.

### Why changing `#define BB903_STRIP_H` alone is unsafe

- `BB903_FULL_MASK` is a hard-coded 10-strip `0x03FF`; 15 strips
  would need coverage through bit 14 (`0x7FFF`).
- `BB903_WAVE_MASK`, `BB903_STATUS_MASK`,
  `BB431_SEQ_HEADER_MASK` and row masks, and Home page dirty masks
  are all hard-coded to pixel bands expressed as 24-pixel strips.
- Specific uses of strip indices **7, 8, 9** (including a
  `bb903_prepared_strip==9u` check) must be relocated by physical
  pixel coordinates, not mechanically renumbered.
- Preserve 240-pixel width, alignment, non-blocking LCD DMA, buffers'
  ownership during transfers, waveform incremental cache, font clipping,
  transport feedback, status persistence, and full-page invalidation.
- 15 versus 10 strips means **50% more LCD transfer operations per full
  screen refresh**; the per-transfer overhead and real-time audio/LED
  responsiveness must be measured. Earlier owner LED flicker problems
  make this a key regression risk, not a trivial edit.
- Rendering only selected dirty regions is still essential; do not
  restore full-screen redraws on every audio/control tick.

## Proposed UI direction

Home page: one scrolling, high-contrast list for SAMPLE / SYNTH /
BASS / DRUM / MIXER with an indexed selection and short sublabels;
persistent compact BPM, transport and battery header; transport
play/record states use restrained accents; selection is orange;
editing-waveform start/end retain distinguishable highlights.
Preserve existing encoder/buttons, key-page navigation, physical
transport indicators and existing FX/sequencer functionality.

The five Home boxes are at `bb430_render_home` in the historical
ancestor; renderer dispatch includes all pages in
`bb903_render_strip`, so its full **19,578 linked bytes are not the
reclaimable Home-page budget**. A real A/B linked build is necessary
to quantify saved code from a leaner Home implementation.

## Acceptance gates for a future source-only prototype

1. Freeze the exact owner-verified FM816 source, native ELF, hashes,
   sound banks, review package, source-authenticating checks and
   validated app/RAM reserves before any experimental C patch.
2. Isolated UI-only candidate on a separate development branch,
   with no changes to audio, mixer, samples, drums, USB, NOR ownership,
   OTA, project data or firmware transfer protocol.
3. Native A/B links must show real delta in `.text`, `.bss`,
   compiled app gap and linked RAM margin, not just C source lines.
4. Synthetic pixel-strip rendering tests for each Home/seq/chop/status
   region with dirty mask and LCD range coverage, plus tests for all
   15 strips and non-overwritten DMA buffers.
5. Hardware trial only after independent full FWSC/package preflight
   and owner approval, if ever: check audio polyphony + delay +
   sampling + drum sequencer while navigating/repainting, LED
   stability, waveform markers, transport/record indicators, UI
   latency and power-cycle integrity. Retain original FM816 rollback.
6. Treat old-MPC Home list and strip-height optimisation as **separate
   A/B experiments** to attribute savings and performance effects.

**Decision:** text-list/limited-colour UI is a strong aesthetic
candidate; the most quantifiable RAM target is *reducing the
double-buffered RGB565 strip height from 24 to 16 rows*. Do not yet
modify/flash firmware. The capacity numbers above are calculated
upper bounds until a fresh linked experiment confirms them.
