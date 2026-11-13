# B145 FM816 — MPC UI, Timer5 LED and RAM/flash resource review

**Review only. No device access, firmware package, flashing, USB/MIDI/NOR writes or Companion edits.**

## Starting point

Original FM816 is owner-tested with project recovery; B138 combined is
owner-linked, NOT hardware-tested. B138 linked native app = 344,784 B,
free linked static RAM = 11,184 B, code-to-BBD1 gap = 7,184 B and
double RGB565 LCD buffers = 15,360 B. B138 recovers 7,680 B RAM and
640 B linked program against the original FM816; audio real-time
headroom and device behaviour remain unverified.

## Three measured variants

The new script is scripts/beta145_fm816_ui_led_lab.py.
Each candidate uses a fresh output folder under
hardware/ac791n/build/beta145_fm816_ui_led_review/.

- **ui**: same B138 15-strip double-DMA driver and all original music,
  waveform editor and sequencing logic. Orange 5px header stripe on
  the three SEQ pages, improved neutral text contrast; only the
  presentation colors change. No extra RAM saving claimed.
- **irq**: native compiler experiment against the pinned Sloop FM1
  HAL at d691ba7b2d922f1a1f41a3622cffe29ce41c5506. Its existing
  one-column fm1_input_tick() performs BOTH LED and key scans on
  TIMER5 rather than running a competing LED-only ISR while foreground
  scans keys. The foreground reads an atomic snapshot of edges/encoder
  counts. Logical LED states are staged then atomically published
  as one 11-column LED frame. Boot OCT-DOWN recovery is explicitly
  polled on the correct state *before* enabling TIMER5.
  **NOT APPROVED TO FLASH OR TEST ON HARDWARE.**
- **combined**: both changes, to independently compare linked size
  and resource margins. Unlike B141 it does not use experimental
  width-aware rectangle DMA transfers.

Hard linker gates: exact original USB/Bass/drum identity/validator,
15,360-B double-buffer symbol, minimum 4,096 B code gap, minimum
3,072 B static RAM reserve, B138 native BIN/source hashes and preserved
musical source functions. Generated C/BIN/ELF are explicitly NOT FWSC.

## Critical blockers to TIMER5 firmware hardware use

**Even a successful JieLi link does not make IRQ variant safe to flash.**

1. NOR/XIP operations: project FLASH SAVE/LOAD, drum-bank hot-swap,
   USB firmware update and recovery may suspend the flash bus.
   ISR code AND TRANSITIVE CALLEES/LOOKUP DATA must be executable
   without reading XIP while NOR is busy, or IRQ63 must be properly
   suspended around every path. B145 requests fast-RAM functions and
   initialised RAM lookup tables via Clang section pragmas, and the
   native linker checks all named input helpers/tables. This still
   does NOT prove the complete ISR callgraph, IRQ stack safety,
   or all NOR/USB transaction boundaries; a live flash write
   could still be interrupted. Flash-journal corruption is unacceptable.
2. IRQ vector ownership and audio: check TIMER5 is not occupied by
   current FM816 or bootloader, and 10kHz input scanning cannot
   starve the foreground ALNK0 audio/FX service.
3. Foreground/IRQ races: all note/button/encoder edges need rigorous
   snapshots, exact debounce, atomic LED-frame publication and
   recovery key tests, including possible timer start fallback.
4. Playback, fast LED changes and all WAV/SEQ views must be tested
   under an intentionally controlled A/B trial only AFTER separate
   firmware packaging/rollback approval. No change to the owner
   tested 1.3.4 Companion, project copy or flash journal now.
5. Retain undo buffers, sound ROM fallbacks, DX7/MSFA tables and
   snapshot scratch until independently proven redundant. More RAM
   "harvest" requires a justified allocation and native link data.

Public M-VAVE V14 and the Sloop HAL are both GPL projects, but
this variant imports **no** new manufacturer's C code; it uses the
exact already pinned Sloop implementation.

## Mac offline commands

First inspect the git status. If the local branch exists already,
switch normally instead of using --track. Never force-reset changes.

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short --branch
    git fetch origin
    git switch --track origin/feature/fm816-b145-ui-led-resource
    python3 -m unittest discover -s tests/beta124 -q
    python3 scripts/beta145_fm816_ui_led_lab.py --source-only --variant ui
    python3 scripts/beta145_fm816_ui_led_lab.py --link-review --variant ui
    python3 scripts/beta145_fm816_ui_led_lab.py --source-only --variant irq
    python3 scripts/beta145_fm816_ui_led_lab.py --link-review --variant irq
    python3 scripts/beta145_fm816_ui_led_lab.py --source-only --variant combined
    python3 scripts/beta145_fm816_ui_led_lab.py --link-review --variant combined

The B145 build deliberately STOPs if a source fingerprint, original
B138 Mac linker proof, sound-bank identity or memory reserve differs.

## Interpretation

The UI-only link is the leading candidate to refine next. The
IRQ and combined builds, even if compiled, are **code/resource feasibility
results only**. They need XIP-safe IRQ audit, interrupt stack timing,
complete recovery/OTA/NOR critical-section analysis and separate
physical test approval before considering them for the real FM-1.
