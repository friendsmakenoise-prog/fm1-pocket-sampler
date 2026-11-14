# Beta152 — FM818 SEQ text recovery + real dim page LEDs

**Owner evidence, 14 November 2026:** FM817 Beta148 firmware booted,
sound-profile restore completed with **all changed components passing
physical readback**, and the **buttons no longer flicker**. Restore UI
generated a verified *Before Restore* physical backup and instructed
the owner to reboot before playback. Do not alter the current FM817
firmware, app's sound-transfer protocol, drum-bank bank contents,
sample/project storage or known-good backup.

Owner photograph (Drum Sequence / RIM): the **BAR / STEP** navigation
caption on the second row is half-height. The user requests dimly
illuminated *available* controls on each page, with focused/active
controls full brightness, without reintroducing LED strobe/flicker.

## Confirmed text-clipping root cause

- Beta136's combined MPC display changed **24px × 10** LCD strips
  to **16px × 15** strips for lower display-buffer RAM.
- The Drum sequencer `bb52_render()` still gates **both** its
  navigation line and grid with `sy + BB903_STRIP_H > 44u`.
- The nav glyphs start at **y=29** and occupy rows **29..35**.
  A 16px strip `sy=16` (rows 16..31) fails the old
  `16+16>44` condition. The next strip `sy=32` draws
  rows 32..35. That drops the first **3 of 7** glyph rows, matching
  the user's photograph.
- Change **only** this Drum sequence visibility condition to
  `sy + BB903_STRIP_H > 29u`. Keep the actual 4×16 sequencer
  grid starting at y44 unchanged. At `sy=16`, the caption's top
  3 rows are rendered; at `sy=32`, the bottom 4.
- A/B/C/FM and Bass sequencing functions are **byte-identical**.

## Physical LED dimming — native pinned Sloop capability

Pinned source:
`isod89/sloop-fm1` HAL at
`d691ba7b2d922f1a1f41a3622cffe29ce41c5506`,
`firmware/hal/fm1_input.h`.

This exact original HAL already has two physical brightness layers:

- `fm1_led[col]`: **bright**, kept lit through the column's regular
  ~95us matrix tick;
- `fm1_led_dim[col]`: **dim**, ~4us (`FM1_GLOW_NS=4000`)
  short pulse **every** 11-column frame (~910Hz); full brightness
  automatically wins over dim where masks overlap.
- Optional `fm1_led_bg` background isn't used by this change.

Beta147/148 FM817 already uses one successful **10kHz Timer5**
matrix/key/LED scanner. Beta152 retains the **same** ISR, scan function,
key matrix, boot polling fallback and atomic full-bright publication.
It adds a corresponding **foreground dim staging array**, an IRQ-owned
`bb152_irq_dim` array, a foreground-only dim-key mapping helper, and
publishes both bright and dim masks in **one** existing CLI-protected
`bb145_led_publish()`. No extra interrupts, duplicate 595 writes,
new flash/NOR protocol, or software low-frequency PWM.

### Page-by-page lighting classification

| Page / context | Full brightness | Dim glow for available actions |
|---|---|---|
| HOME | HOME selected, existing selected/active states | PLAY, SEL, SAVE and other already available controls |
| SAMPLER / EDIT | EDIT when active; current A/B/C track; live PLAY/REC | other A/B/C tracks, SEQ, GLO and page action controls |
| SEQ A/B/C | SEQ; selected A/B/C track; active PLAY/REC / selected mode | other A/B/C tracks, FX apply-quantise, ARP click, GLO tools, SEL, EDIT, OCT± |
| SEQ FM | SEQ; active FM note edit, PLAY/REC | FX, ARP, GLO, SEL, OCT± and other actual page controls |
| SEQ DRUM | SEQ; the selected unmuted drum pad; active PLAY/REC | all other 16 pads, FX/ARP/GLO/SEL/EDIT/OCT± |
| BASS SEQ | SEQ; active PLAY/REC, mute/timing state | real FX, ARP, GLO, SEL, OCT± buttons (older mask lit only SEQ/REC) |
| DRUM pads | selected unmuted drum | other sample pads as landmarks |
| MIXER / SYNTH / BASS | existing active state lighting and track status | pages' existing available button mask without forcing every button full |

"Dim" is a real HAL pulse layer, not blinking or simulated reduced
brightness. The perceived ratio depends on the LED, ambient light and
actual scan load. Physical stability and visible dimness **must be
confirmed** on hardware, not inferred from the source alone.

## First owner Mac test — offline fixture hash versus native baseline

Owner's first Beta152 Mac attempt ran **11 tests, one failure**.
The failed test incorrectly asserted that its *synthetic* B147 source
reconstructed from `hardware/ac791n/reference/FM793_verified_source.c`
would hash identically to the **actual user-linked B147** source.

- FM793-based synthetic fixture SHA-256:
  `841d23b724add054e5df298040eb75086cc5a6db92f8f6ed974aaf4aa371882b`
- Owner-linked B147 `combined` source SHA-256:
  `a03ca801dd61dc2cd4690f53ba93aa15fdff07b7372b05e8fe15535df39184bd`
- Owner-linked B147 native app SHA-256:
  `fdfe12a7946fc50a6973408b009f26c4a9badf86cbf3d34bb02993071e6b628c`

These two generated C files are **not identical**. The fixture begins
at the saved FM793 reference; the production linker path starts with
`beta136_fm816_mpc_review.validated_baseline()` at the independently
verified Beta126 generated firmware source, then reconstructs Beta138
and B147. The production `parent_source()` still verifies the exact
**a03ca8** SHA and the exact B138/native artifacts before proceeding.

**Corrected only the test**, NOT the build fingerprint or source.
The suite now has **12 tests**: it verifies the FM793 fixture hash
separately and exercises the real `parent_source()` SHA gate under a
mocked fixture input, including an explicit fail-closed rejection of
an unmatched native parent. The 12-test suite and Mac native link are
not yet rerun by the owner. No actual firmware or sound files changed.

## Owner Mac native linker failure — TIMER4 helper distance

Owner ran the corrected Beta152 checks on 14 November 2026:

- **12/12 offline tests passed.**
- **Source-only review passed**, output SHA-256
  `dc0e09ca8e5abb275576c089fb1cdc67909f7ff0c9d2aee44e45a0fad14fca79`
  (pre-fix source, kept immutable in the content-addressed review folder).
- First Mac-native JieLi link failed specifically with
  `R_PI32V2_LONG_JUMP_23M2 against fm1_ticks` in
  `fm1_input_tick` at `.ram_text+0xca`.
- No binary link success, no FWSC, no firmware flash or physical
  LED test resulted from this attempt.

**Actual cause:** In pinned Sloop `firmware/hal/fm1_time.h`,
`fm1_ticks()` is `static inline uint32_t fm1_ticks(void)`, a helper
that simply returns the *volatile* `FM1_T4_CNT` TIMER4 peripheral
register at `0x10804`. It is not a RAM data variable.
With the new dim glow branch, `-Os` chose an **out-of-line call**
to this flash-resident helper from the fast-RAM
`fm1_input_tick()`. The Pi32v2 long-jump relocation cannot reach
across the RAM/flash address gap. The proven non-dim B147 binary did
not hit this branch.

**Targeted native fix in B152:** Immediately before including the
pinned Sloop `fm1_input.h`, define the *function-like* macro
`#define fm1_ticks() FM1_T4_CNT`. The already included pinned
`fm1_time.h` defines `FM1_T4_CNT` as the same volatile MMIO read.
`#undef fm1_ticks` immediately after that input HAL include. This
forces each tick timestamp inside the RAM IRQ scanner to read TIMER4
directly, with no XIP function call, while leaving all foreground
uses of `fm1_ticks()` unchanged. There is no second timer, no
modified Timer5 IRQ rate and no changed dim pulse duration.

New regression tests check the exact HAL-only definition/undef
ordering and fail closed if `fm1_time.h` moves. Focused Beta152
tests now **14** and the revised native link have **NOT YET been
run on the owner's Mac**.

## Current source and native build arrangement

Branch: `feature/fm818-b152-seq-text-led-dim-review`, based
on the owner-successful FM817/B148 firmware branch (not Companion).
New:
`scripts/beta152_fm818_seq_led_dim_lab.py`.
Tests:
`tests/beta124/test_beta152_fm818_seq_led_dim_lab.py`.

These reconstruct the exact B147 combined source, pinned SHA-256
`a03ca801dd61dc2cd4690f53ba93aa15fdff07b7372b05e8fe15535df39184bd`;
the owner's B147 native SHA-256 was
`fdfe12a7946fc50a6973408b009f26c4a9badf86cbf3d34bb02993071e6b628c`.
The revised native link is separate and content-addressed.

**Next Mac commands** (development review only):

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm818-b152-seq-text-led-dim-review

python3 -m unittest discover -s tests/beta124 -p 'test_beta152_fm818_seq_led_dim_lab.py' -q && \
python3 scripts/beta152_fm818_seq_led_dim_lab.py --source-only && \
python3 scripts/beta152_fm818_seq_led_dim_lab.py --link-review
```

A successful source-only review **doesn't yet prove** the extra dim
layer links or meets RAM/flash reserves. The Mac-native review must
confirm Timer5 `bb145_timer5_irq` and `fm1_input_tick` in SRAM,
`bb152_irq_dim` in .bss/.data, 15,360-byte double LCD strips,
≥3KiB free static RAM and ≥4KiB code-to-BBD1 gap.
It preserves full USB/dx7/drum markers, audio and project code.

This script does **not package or flash a FWSC**. When the revised
JieLi link passes, prepare a **separate versioned FM818 experimental
package** with the reviewed FM817 drum-bank bytes and independent
CRC/SHA verification. This is a manual, owner-controlled development
step, not an automatic firmware install. Preserve the current working
FM817 firmware and archive and avoid unique songs during first tests.

**Companion compatibility dependency:** the owner's currently working
complete Companion 1.3.7 intentionally enforces exact **FM-1_817** live
firmware identity and firmware-package SHA. An FM818 physical trial would
make that Companion reject sound restoration again unless we first provide
a matching *complete* Companion update accepting FM818 and preserving the
existing FM816/FM817 archive formats. Do **not** distribute an FM818 trial
FWSC for routine owner installation before that integration and rollback
workflow is ready. This is a functional compatibility concern, not a
power-cut recovery test.

Owner-directed deliberate power-cut fault injection remains
**deferred**. Real normal-operation checks (especially dimming
impact on audio latency, refresh, keys and project loading) are
still needed before calling an experimental build stable.

## Status

Source implementation and regression tests committed; **new Mac tests,
new native link, and physical LED dimness are not yet verified**.
No USB/MIDI/NOR/firmware writes have been executed by this work.
