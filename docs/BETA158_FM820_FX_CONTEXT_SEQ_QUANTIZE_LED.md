# Beta158 — FM820 FX return + truthful Sequencer FX LED

## Physical owner feedback, 15 November 2026

**FM819 firmware and the complete Mac Companion 1.3.9 have both been
installed successfully on the actual FM-1. Companion backups and project
operations work.** Owner identifies two residual interface concerns:

1. From **Mixer**, pressing FX repeatedly walks DELAY -> CRUSH but now
   returns to **Drums** instead of the Mixer that launched it. The
   **Drum page FX sequence is otherwise correct**.
2. On Sequencer pages, FX is dimly illuminated but the owner does not
   recall a function, and wonders whether it could link to the FX page.

The confirmed working FM819 (including the now-pleasant brighter 6us
LED glow) remains installed. No device update or sound rewrite should
occur merely to audit these UI refinements.

## Exact code diagnosis — source inspection, not guesswork

The physical `bb430_handle_buttons` dispatcher has three distinct
FX handling routes:

- `BB430_PAGE_SEQ` (Drum/A/B/C/FM): the existing sequencer
  handler calls **`bb440_quantize_current()`** on FX press. This
  is **Apply Quantize**, not a shortcut to Delay/Crush effects.
- `BB65_PAGE_BASS_SEQ`: FX calls **`bb66_quantise()`**.
  Same quantize intent for the Bass lane.
- On all other functional non-HOME pages (including Mixer, Drum,
  Sampler, Synth and Bass performance pages) FX calls
  **`bb74_fx_press(notes)`**, which controls
  DELAY -> CRUSH -> saved origin page.

Both main and Bass sequencer key handlers explicitly `return` before
handling FX when their respective GLO Tools overlay is open
(`bb440_tools_open`, `bb66_tools_open`). Their actual quantizers also
return immediately during **recording** or **count-in**
(`bb440_recording_active`, `bb66_recording`, `bb440_countin_active`).
**Therefore FX glows only when Apply Quantize is available, and is dark
when Tools, recording or count-in makes that action unavailable.**

A previous B155 change incorrectly introduced:

```c
bb74_fx_return_page=(uint8_t)(
    bb430_page==BB430_PAGE_MIXER ?
    BB430_PAGE_DRUM : bb430_page);
```

This forced the Mixer origin to return to Drum, violating the user's
navigation expectations. Crucially, the Drum page had its *own*
`bb430_page` origin correctly available; no forced return needed.

## Two minimal firmware changes

New B158 review source:

`scripts/beta158_fm820_fx_context_seq_glow_review.py`

Base: **the exact physically tested FM819 B155 source SHA-256**
`657f56b55b6446bfd67130068a695f7945cd103ebc93c8eaa9bb62714f066ad8`,
native app SHA
`5c6815c8efbb40065f630cf0566c48ea4701f1347b113023473e981938d9e9c7`.

1. **`bb74_fx_press`**: only restore the prior, general
   `bb74_fx_return_page=bb430_page` assignment; keep the
   DELAY -> CRUSH -> saved origin progression, original FX layer,
   envelope/LFO/edit overlay restoration, input edge suppression
   and page invalidation exactly intact.

   Intended returns:
   - **Mixer -> Delay -> Crush -> Mixer**
   - **Drum -> Delay -> Crush -> Drum**
   - **Synth/Bass/Sampler -> Delay -> Crush -> their respective origin**.

2. **`bb430_set_leds`**: on the main Sequencer or Bass Sequencer
   only, remove FX from the dim available-button mask while the corresponding Tools overlay is open, or while recording
   or count-in is active (exactly matching the quantize handler's
   early-return conditions). Keep FX **dim** when Apply Quantize can
   really run.
   Do **not** reassign quantize to an effects navigation shortcut.
   Existing bright FX quick-layer buttons and nonseq FX dim markers
   remain unaffected.

**Explicitly untouched**: 6,000 ns true dim pulse, proven 10 kHz
Timer5 key/LED scanner, fast ISR and IRQ-owned SRAM buffers, 16-row
LCD strip mapping, all sequencer data and grid logic, audio DSP,
drum-bank storage, project save/load, ABC/DX7/Bass/Drum USB
writers and physical restore/rollback protections.

## Next Mac source and native-only preflight

The new B158 script produces content-addressed **source and native
JieLi link review artifacts ONLY**, not an installable firmware.

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm820-b158-fx-context-seq-glow-review

python3 -m unittest discover -s tests/beta124 \
  -p 'test_beta158_fm820_fx_context_seq_glow_review.py' -q && \
python3 scripts/beta158_fm820_fx_context_seq_glow_review.py --source-only && \
python3 scripts/beta158_fm820_fx_context_seq_glow_review.py --link-review
```

If already on the branch, use `git pull --ff-only origin
feature/fm820-b158-fx-context-seq-glow-review`; never force-reset
ignored firmware build folders.

Native output should preserve the linked audio and USB markers, 16px
LCD buffers and single Timer5 scanner in `.ram_text`, native
`bb152_irq_dim` in SRAM, and keep at least 3KiB static RAM plus
4KiB separation from the BBD1 drum bank.

After real owner native-link PASS, any future **FM820 firmware FWSC**
must be derived from the exact currently working FM819 and be
SHA/CRC-audited, with unchanged BBD1 contents and app gap checks.
Before *any* FM820 physical flash, install a matching **complete
Companion** with pinned live FM-1_820 identity and exact FWSC SHA;
continue reading FM816, FM817, FM818, FM819 profile archives
offline. Preserve the current full 1.3.9 app, FM819 firmware and all
existing sound backups. Extreme power-cut stress remains deferred
by owner.

## Status

Source patch and 14 regression tests committed. **GitHub CI,
owner Mac tests and native JieLi link have not yet been reported.**
No new firmware package, device flash or sound transfer performed.
