# Beta140 — M-VAVE FM1 Open display strategy vs FM816/Beta138

**Investigation only, 13 November 2026.** No physical device accesses,
NOR/USB/MIDI calls, firmware source edits, image packaging or flash approval.
The owner's Beta138 native linked display experiments remain intact.
This separate branch deliberately does **not** implement or merge the
independent TIMER5 LED-scanner research.

## Official upstream provenance and actual implementation

The manufacturer's public repository:
[m-vave/fm1_open](https://github.com/m-vave/fm1_open) pinned to
[4c7496daac04a95ff10d1afdcc8f9ead2dbabc41](https://github.com/m-vave/fm1_open/tree/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41)
(official FM1 Open V14 as inspected here).

Sources:
- [app/screen.c](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/app/screen.c)
  manages 16-row paint bands and dirty horizontal bounds, caches,
  queued redraws, and bounded work.
- [app/board/lcd.inc](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/app/board/lcd.inc)
  drives an ST7789 via an SPI1 DMA-capable adapter.
- [app/board/fm1_lcd_hw.h](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/app/board/fm1_lcd_hw.h)
  exposes low-level SPI1 registers, completion, error recovery.
- [sdk/include/fm1.h](https://github.com/m-vave/fm1_open/blob/4c7496daac04a95ff10d1afdcc8f9ead2dbabc41/sdk/include/fm1.h)
  documents the borrowed-buffer lifetime and 240 × 16-pixel maximum.

### What the public renderer demonstrably does

1. Keeps **one** RGB565 pixel buffer for a 240 × 16 band:
   `240 × 16 × 2 = 7,680 B` of screen pixel memory. Additional
   invalidation arrays/cache data are separate, so 7,680 B is *not*
   its total display RAM usage.
2. Per band, tracks a dirty **left and right x coordinate** as well
   as the 16-row vertical region; narrow changed text need not
   transfer all 240 columns. It tightly packs pixels in the
   resulting rectangle.
3. Detects changed page/parameter state with cached signatures,
   selectively invalidates the affected regions, and coalesces
   incomplete dirty bands. Incoming changes can supersede an
   unfinished frame, rather than forcing the LCD to display a
   backlog of outdated encoder positions.
4. Checks `fm1_screen_pending()` before touching its **single
   borrowed pixel buffer** again. The nonblocking submit path
   reports busy rather than overwriting a DMA buffer in flight.
   The control loop prepares more work only after DMA completion.
5. `paint_flush()` uses a nominal **4 ms foreground work budget**
   per invocation. This is a post-transfer elapsed-time check,
   **not a hard real-time execution bound**: an individual draw
   routine or transfer setup may take longer.
6. Rebuilds animation state approximately every **33 ms**, or
   sooner on input/page change. Redraw flushes can continue on
   intervening polls.
7. The hardware adapter watches for stuck nonblocking transfers
   and attempts recovery after **20 ms**. However, several
   synchronous display helpers still use waits. Calling the
   official implementation 'entirely nonblocking' would be false.
8. The panel matrix is TIMER5/interrupt-driven and sent by SPI2,
   while the LCD uses SPI1. These are **separate peripherals**;
   CPU/IRQ/flash stalls can still affect both.

### Precise comparison with owner-linked FM816/Beta138

The existing FM816 lineage has RGB565 double buffers, dirty
**vertical strip masks**, and cooperative SPI1 LCD DMA completion.
It renders and flushes at the **full width of 240 pixels**, even
for a small status caption update. Beta138 uses 15 strips of
16 rows, 2 × 240 × 16 × 2 = **15,360 B** of buffer RAM. The
original FM816 used 10 × 24-row strips, 23,040 B of buffers.

The FM816 local `bb903_lcd_ready()` checks SPI completion before
calling `lcd_sync()`; `bb903_ui_service` chooses the next dirty
strip and can draw a second buffer while DMA holds the first.
Do **not** blindly replace this ownership model with the official
single-buffer model without proving the audio/transport latency
regressions are acceptable. The current FM816
`bb903_mark` API carries only a strip bitmap, not x-range damage.

| Change | Idealized saving | Reality / safety |
| --- | --- | --- |
| Already linked Beta138 24→16-row double buffers | **7,680 B static RAM** | Verified actual native link; hardware display/audio still untested |
| Add width-aware dirty rectangles (keep double buffers) | Up to 83.3% fewer pixel bytes for a 40px-wide changed band | Requires detailed x-range invalidations and stride/packing changes; zero saving on full-width waveforms/pages |
| Switch 16-row *double* → *single* buffer | **7,680 B additional pixel buffer RAM**, theoretical | May cause foreground waiting and more audio/LED jitter; not yet justified |
| Use cache-based selective redraw | Fewer changed regions rendered | Existing dirty masks/cache already do some of this; measure a controlled delta, preserve waveform pixel freshness |
| Budget LCD work and prioritize recent input | Lower bursty foreground load | Need real timer/CPU/latency measurements, overrun counters and page-specific tests |
| Add transfer-stall recovery | Avoid endless stuck LCD transfers | Depends on exact FM816 HAL SPI semantics and safe recovery; never reset SPI mid-active sound/transfer without validated ownership |

For illustration, a 40 × 16 update sends
`40 × 16 × 2 = 1,280` RGB565 pixel bytes vs
`240 × 16 × 2 = 7,680` bytes in a full-width band:
**6,400 B/83.3% less pixel payload** for that band only. It
does **not** directly reclaim app flash or static RAM.

The official single buffer could reduce pixel buffer memory from
15,360 to 7,680 B, making *total* linked free RAM ~18,864 B if
literally no extra state, code/data, padding or memory is added.
**This is an untested arithmetic upper-bound scenario, not usable
DSP RAM nor an agreed next change.**

## Best controlled next experiments

**Priority 1 — full-width buffer, x-range tracking and transfer
shape without touching LED driver:**
- Keep **two 16-row buffers** and the entire FM816 waveform/
  sequencer and audio-service pipeline.
- Introduce `dirty_left[15]` / `dirty_right[15]`
  tracking alongside the existing protected 16-bit dirty mask,
  initially **default to full width** for any invalidation whose
  exact affected rectangle cannot be proved.
- Give narrow, independently audited horizontal rectangles only
  to innocuous Home list cursor/transport/BPM, battery, static
  captions and performance counters.
- Update the DMA producer to **pack width × 16 tightly** into its
  existing RGB565 buffers; ensure screen clipping and any byte
  order conversion remain unchanged. Preserve one-buffer-is-busy
  invariant and the original waveform peak cache.
- Compare static `.text` / `.bss`, actual amount sent to SPI,
  redraw latency and number of transfers against Beta138. If
  memory/code overhead erases the benefit, revert the experiment.

**Priority 2 — bounded scheduler and stale-redraw suppression:**
- Only after Priority 1, bound painting work per service
  invocation and/or prefer new transport/REC/selection dirty bands.
- Critical realtime audio input and transport stay ahead of the
  LCD. Never skip waveform/recording cursor refresh indefinitely.
- Use output counters to measure missed LCD deadlines, maximum
  pending DMA duration, and input/audio jitter, rather than
  assuming that a 4 ms work loop cures flicker.

**Priority 3 — single-buffer A/B only if warranted:**
- Keep a distinct experiment with hard checks against CPU stalls.
  One active buffer must not be modified until DMA completes.
  Real sequential full-screen repaint may be slower; retain
  Beta138 double-buffer fallback if so.

**LED integration remains separate:** once the above experiments
are measured, the Timer5 scanner can be combined in a fourth,
explicit A/B test. This avoids confusing LED scan fixes with
screen-rendering improvements.

## Protected acceptance tests before any firmware trial

- Sample A/B/C waveforms, start/end markers, chops, zoom and
  recording; do not assume a small x-range for a changing waveform.
- Every sampler, FM, Bass and drum sequencer lane, selected step,
  playhead, length indicators, REC/OVR and transport indicators.
- Mixer/mute/FX, live sound bank and 16 drum pads, firmware-safe
  rollback and all portable project/Companion workflows.
- LCD clipped rectangles at x=0/239, y=0/239, exact 16-row
  boundaries, both DMA buffers and full-page clearing.
- Concurrent held notes, playback, WAV updates, USB transfers,
  visual scrolling and rotary changes while watching audio
  overruns, input scan cadence and LED appearance.
- 4 KiB app gap and 3 KiB static RAM reserves; no new NOR
  allocations, no flash packaging before independent audit.

## License and compatibility

Public M-VAVE APP sources carry GPLv3 with an SDK linking
exception; the proprietary SDK has separate terms. The analysis
records **architectural facts** and does not copy upstream C
into our project's independent firmware. Reuse would require
separate provenance, license and compatibility review.

**Conclusion:** yes, study and adapt the **bounded, dirty-rectangle
transfer scheduling** first, while preserving our proven
double-buffer DMA approach. The official renderer demonstrates
a viable reduced-transfer technique on the same LCD platform;
it does **not** establish that our audio, firmware layout or
buttons will be unaffected without independent build/hardware
tests.
