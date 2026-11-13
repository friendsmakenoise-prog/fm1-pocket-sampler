# FM816 LED flicker: official FM1 Open Timer5 matrix-scan comparison

**Read-only investigation, 13 November 2026. No source code copied or
transplanted, no FM816/Companion change, no firmware image, no MIDI/USB/NOR
access, and no flashing approval.**

## Reproducible source of evidence

M-VAVE's **public official** repository `m-vave/fm1_open` was reviewed
at the pinned `main` commit
`4c7496daac04a95ff10d1afdcc8f9ead2dbabc41`
(2026-10-21). The key upstream files are:

- [app/board/device.c](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/app/board/device.c):
  `fm1_device_start(fm1_input_tick)` sets Timer4 as a 24 MHz timebase
  and Timer5 for **10 kHz** panel ticks; connects Timer5 interrupt 63,
  priority 5, to a small scan callback.
- [app/board/fm1_input.h](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/app/board/fm1_input.h):
  `fm1_input_tick` advances one of **11 columns** per tick and queues
  a two-byte shift-register write via **SPI2 DMA**. It checks DMA
  completion and returns promptly rather than busy-waiting inside IRQ.
  It latches the current LED column while gathering the keyboard input,
  and debounces and decodes keys/encoders after a whole matrix sweep.
  Its scan-state/IRQ code is explicitly marked for fast audio/data RAM.
- [app/board/panel.c](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/app/board/panel.c):
  controls are started by registering the timer callback; app state
  snapshots use interrupt-protected transfers; `fm1_led_set` remains
  separate from the physical scan.
- [app/board/lcd.inc](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/app/board/lcd.inc)
  and [app/board/fm1_lcd_hw.h](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/app/board/fm1_lcd_hw.h):
  display transfers use **SPI1** independently; LCD work cannot
  directly delay the TIMER5 panel scan unless interrupts or DMA are
  blocked/starved.
- [app/board/audio.c](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/app/board/audio.c)
  and [fm1_audio.h](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/app/board/fm1_audio.h):
  this build uses a separate audio IRQ 11 (declared priority 4).
  Do **not** assume priority number order or spare interrupt capacity
  in our FM816 runtime without checking the exact old JieLi interrupt
  controller and audio ISR implementation.

The official README identifies its app as **FM1 Open V14** and notes
that original/bespoke firmware projects and sample formats are not
interchangeable. It uses a binary SDK and a distinct project layout.
We should not flash, merge or wholesale port its firmware into the
existing custom FM816 simply to address LEDs.

## Comparison with our owner-linked FM816 / B138

In the locally owner-reviewed **Beta138 combined source**, the
unmodified `bb64_input_scan` is called from
`normal_loop` **after `bb_audio_service()`**, then another
audio-service call; it reads 11 LED/input columns and **busy-waits
`bb64_led_dwell_us` per column**. This scan is foreground-driven,
so foreground audio, input and LCD work can change its recurrence.
Dwell adapts to a smoothed period and saturates at 72 microseconds.
`bb430_set_leds` recomputes which buttons are logically lit;
`bb903_ui_service` drives dirty LCD strips in that same loop.
There is no visible Timer5 setup or interrupt attachment in the
generated application C, but this is **not proof** that the
underlying FM816 binary HAL/SDK does not use Timer5 elsewhere.

Historical attempts FM776 (half-duty available LEDs) and FM777
(cooperative LED-only heartbeat at a 12 ms eligibility gap) failed
to eliminate the owner's visible strobing; FM778 deliberately
retained the earlier scanner. The manufacturer's **hardware-paced**
approach is materially different. It is an excellent candidate to
investigate, **not a guaranteed cure**.

A 10 kHz opportunity is a 100 microsecond period; with 11 columns
the *ideal* complete sweep is 1.1 ms, approximately 909 Hz. This
assumes no missed DMA transfer or high-priority interrupt delays,
and is **not a measurement of observed physical PWM frequency**.

### Owner-provided Beta138 ZIP, independently examined offline

`beta138_fm816_mpc_ui_review.zip` contains the three Mac JieLi
link-only variants. For **theme**, **strip** and **combined**,
the actual native BIN and generated C SHA-256 each match their
respective review reports. All are explicitly
`flash_approved=false`, with no FWSC. These are actual
**native linker results**, not LCD timing or button LED tests.

| Variant | Native application B | Free linked static RAM B | LCD buffer B |
| --- | ---: | ---: | ---: |
| Original FM816 | 345,424 | 3,504 | 23,040 |
| Theme-only | 344,848 | 3,504 | 23,040 |
| 16-row only | 345,360 | 11,184 | 15,360 |
| Combined | 344,784 | 11,184 | 15,360 |

The original double-buffered LCD is not simply a copy of the
manufacturer's display transport. Its 15-strip Beta138 combined
candidate performs more full-screen transfer calls than original
FM816, so CPU/load and timing need separate testing even if the
new Timer5 scan becomes independent of foreground scheduling.

## Proposed safe migration, **NOT IMPLEMENTED**

**Independent experiment branch only; never fold a direct IRQ rewrite
into the cosmetics change in one unmeasured step.**

1. Freeze SHA-verified FM816 native source, existing boot recovery,
   USB writer, project storage, sample banks, all musical sound and
   transport functions, and the B138 renderer variants.
2. Check timer and DMA ownership in the **exact JieLi HAL and linked
   FM816 application/ram_text**: TIMER4/5 (0x108xx/0x109xx),
   IRQ 63, SPI2 (0x11e00), audio IRQ priorities, interrupt vectors,
   IRQ masking around NOR/USB and M-UPGRADE. Access to registers
   alone in the public V14 code does not prove they are free here.
3. Design a dedicated **nonblocking** timer-paced combined keyboard
   + LED scan (not a second independent LED writer). Preserve the
   original 11-column wiring, row polarity, encoder decoding,
   key debounce, recovery key sequence and page-specific logical
   light map. Limit IRQ work; **no SPI busy-waits and no LCD access**.
   Provide explicit synchronisation between IRQ-produced keyboard
   state and foreground read, and atomic publication of complete LED
   output frames to avoid mid-frame tearing.
4. Measure audio IRQ latency/overruns and sample, drum and synth
   polyphony under timer load **before considering hardware**;
   compare timer-only against original foreground scan and B138
   combined GUI under identical idle/playback/screensaver conditions.
   Verify the 4 KiB code-gap and 3 KiB static RAM reserves, plus
   interrupt stack usage and the additional fast RAM code footprint.
5. Native isolated JieLi links, binary identity/sound-bank proofs and
   negative tests for concurrent recovery, USB writes, boot, power
   save, MIDI and audio. A STOP is never bypassed.
6. Consider an owner-operated *controlled* firmware trial only after
   independent flash-package validation, intact sound/project
   backups and known-good FM816 rollback. Measure LED flicker on
   HOME, SEQ and MIXER **while display updates and all tracks play**.

## Licensing caution

Public M-VAVE **APP** source is GPLv3 with an FM1 binary SDK
linking exception ([license](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/LICENSE.md)).
Do not paste those C implementations into our independent source
without a conscious license/provenance review, notices and any
corresponding-source obligations. Architectural facts
(timer/IRQ/SPI split, scanner scheduling) can guide an independently
reviewed implementation; the binary SDK is separately licensed.

**Engineering conclusion:** This is the most convincing source-based
lead yet for the flashing LEDs. Pursue the timer-owned combined
matrix-scan architecture, **not** dimming hacks or periodic foreground
LED redraws. Hardware behaviour is not yet confirmed for FM816.
