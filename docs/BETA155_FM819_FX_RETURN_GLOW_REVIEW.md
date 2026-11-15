# Beta155 — FM819 usability polish: brighter glow, FX-page return to Drums

**Owner FM818 physical report, 15 November 2026:** the Drum Sequencer
BAR/STEP header is now complete, LEDs no longer flicker and the
4µs native dim lighting is a marked improvement. Remaining feedback:

> "the dim lit keys are arguably a little low and there's one or two
> functions that should have the glow (such as the FX button in certain
> scenarios) ... there's also no way to get from the FX screen to drums
> screen without pressing home ..."

Preserve the booted FM818 experimental firmware, complete Companion
1.3.8, all physically restored samples/projects and the known-good
FM817 rollback files. No automatic device updates.

## Inspection of actual firmware source

Exact starting point: the **owner-linked, hardware-tested** B152 FM818
source SHA-256:

`907e1a2f837506766b9ee709693666407b9f26213a0790aa5ffa9763c9758080`

Owner-reviewed native SHA:
`d23c8166e0b34b397edb14bbd1b5fcce686bf39d01958325db1f5d5b4e4ce097`.

At that stage, linked native size **345,920 bytes**, free static RAM
**10,896 bytes**, BBD1 separation **6,048 bytes**.

### Glow brightness

The pinned Sloop input HAL
`isod89/sloop-fm1` at
`d691ba7b2d922f1a1f41a3622cffe29ce41c5506`
contains the compile-time override:

```c
#ifndef FM1_GLOW_NS
#define FM1_GLOW_NS 4000u
#endif
```

Beta155 scopes `#define FM1_GLOW_NS 6000u` **before** its one
`#include "fm1_input.h"`, with `#undef FM1_GLOW_NS` immediately
afterward. This changes the pulse from **4µs** to **6µs** per matrix
frame (~910 Hz): a 50% pulse-duration increase, not a claim of 50%
perceived brightness. Full-bright on time, TIMER4 ticks, 10 kHz
Timer5 ISR cadence, physical key scanning, LED lines, atomic dim/full
SRAM buffers and the foreground timing helpers remain unchanged.
Physical LED contrast and scan stability require an owner trial.

### Missing FX glow

The global FX button dispatcher operates on **every non-HOME,
non-SEQ, non-BASS_SEQ page**, including over ENV/LFO/EDIT overlays
(since it runs before overlay-specific dispatch).

The Beta152 page availability masks included FX only for SEQ, Bass
SEQ and Mixer, so it remained *unlit* in Sampler, Synth, Drum, Bass and
some overlays even though the key worked.

Beta155 publishes a **dim FX landmark** for exactly that global
dispatcher condition. Existing SEQ/BASS_SEQ FX quantise glow remains;
HOME's unused FX stays off. The quick-Delay/Crush FX layer continues
to use its FULL-bright mask, which the native driver prioritises.

### FX cycle no longer strands Mixer-origin visits

Actual `bb74_fx_press` already cycles:
- first press: open **FX1 DELAY**
- next press: **FX2 CRUSH**
- final press: restore `bb74_fx_return_page`.

The bug: when started in Mixer/FX it saved `return_page=MIXER`;
therefore after CRUSH it returned to Mixer rather than the requested
Drum performance page.

Beta155 chooses `return_page=DRUM` **only** if the quick FX cycle
begins on `BB430_PAGE_MIXER`. Other origin pages (Drum, Sampler,
Synth, Bass) keep their original return destinations. The original
Delay/Crush progression, HOME handling, ENVELOPE/LFO/EDIT overlay
state restore, input-edge suppression, mixer key masks, project
sequencing and playback logic remain unmodified.

## Implementation and boundaries

Branch:
`feature/fm819-b155-fx-return-led-glow-review`

Files:
- `scripts/beta155_fm819_fx_return_glow_review.py`
- `tests/beta124/test_beta155_fm819_fx_return_glow_review.py`

Only intended native C changes:
1. 4µs to 6µs compile-time HAL glow macro.
2. One FX dim-key landmark inside `bb430_set_leds()`.
3. The return-page assignment in `bb74_fx_press()`.

The source linker checks the pinned B152 SHA and protects all
waveform, DSP/audio, drum boot, USB 0x03/0x04/0x05, storage,
LCD navigation, sequencer, physical transport and existing timer
functions byte-for-byte. Native-link gates check that Timer5/scan
remain in `.ram_text`, dim buffer remains static SRAM, 15,360-byte
dual LCD strip buffer, CRC-neutral DX7/Bass validator, 2 native
identity placeholders and original sound-transport symbols.

The script creates **content-addressed source/native review output
only**, *no installable FWSC and no device contact*.

### Mac development preflight

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm819-b155-fx-return-led-glow-review

python3 -m unittest discover -s tests/beta124 \
  -p 'test_beta155_fm819_fx_return_glow_review.py' -q && \
python3 scripts/beta155_fm819_fx_return_glow_review.py --source-only && \
python3 scripts/beta155_fm819_fx_return_glow_review.py --link-review
```

If already on that branch, `git pull --ff-only origin
feature/fm819-b155-fx-return-led-glow-review`.
Source tests and native link **have not yet run on owner's Mac**.

After the owner reports native-link PASS, the next gated sequence is:
- package a new SHA-verified **FM-1_819** experimental firmware
  preserving the exact owner-working FM818 BBD1 drum bank,
  UFW members and JLFS data with byte-exact checks;
- create/install a **matching complete Companion** with FM819
  physical identity and exact new FWSC SHA, retaining FM816/FM817/FM818
  sound-backup compatibility and original archived codecs;
- only then permit owner-run separate M-UPGRADE, test the 6µs
  contrast, FX glow, MIXER → DELAY → CRUSH → DRUM cycle and
  audio/key stability.

Do NOT flash an FM819 app using the existing FM818 Companion 1.3.8:
its legitimate FM-1_818 live gate would block full sound restoration.
Keep all existing experimental and rollback firmware artifacts intact.

**Status:** B155 source implementation/test cases committed, new Mac
native result pending. No sound, project, USB, NOR or firmware write
was performed by this development work.
