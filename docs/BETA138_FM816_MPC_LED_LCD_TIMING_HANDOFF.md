# Beta138 — FM816 MPC UI / flashing-button LED timing audit

**Status: READ-ONLY, review-only experimental branch.** This is not a
new firmware build approval, flash/update package or change to the live
FM-1_816. The original FM816, its sound banks, sequencers, waveform
editing and working Companion 1.3.3 project backups remain unchanged.

## Why this is worth revisiting

The owner previously saw pronounced periodic strobing/flashing of
button LEDs, especially outside the sequencer page. Historical FM776
tried half-duty LEDs; FM777 tried an additional 12 ms cooperative
LED-only scan, and physical testing found the flashing persisted or
became faster. FM778 deliberately reverted to the older FM775 scan
driver and kept **page-specific logical button status**, not dimming
or LED-only heartbeat. Do not reapply FM776/FM777 without a new
measured reason.

Current FM816 generated C inherits this division:

- **Key/LED scan**: `bb64_input_scan()` drives LED columns via
  `fm1__sr_word`, `fm1__keys` and `fm1__led_lines`, scans
  `fm1_in.raw`, and commits input frames through `fm1__frame`.
  It runs from the foreground main loop; no dedicated autonomous LED
  refresh timer is established here.
- **Page lighting logic**: `bb430_set_leds()` computes which
  buttons are lit (including selected drum, mixer mute and active
  transport). It does not itself guarantee even physical LED duty.
- **LCD**: `bb903_ui_service()` cooperates with the LCD SPI/DMA
  `lcd_blit` / `lcd_sync` path and `bb_audio_service()`.
  It renders selected dirty strips while using a double RGB565 buffer.
- **Scheduling commonality**: `normal_loop()` calls audio service,
  the key/LED scan, more audio, input/control/transport services,
  `bb430_set_leds()`, `bb903_ui_service()`, and audio again.
  These paths are not the same low-level driver, but LCD/render/USB/
  audio work affects time until the next LED refresh.

The FM816 LED scan uses
`bb64_led_dwell_us = clamp((smoothed_scan_us*40+425)/850, 32, 72)`,
where incoming scan interval samples are bounded to 200–5,000 us.
This adaptive *dwell* saturates at 72us, so over long intervals
LED duty can still fall substantially.

Illustrative examples from this formula (NOT hardware measurements):

| Hypothetical scan period | LED-on dwell | Duty per LED column |
| --- | ---: | ---: |
| 850 µs | 40 µs | 4.71% |
| 2,000 µs | 72 µs | 3.60% |
| 5,000 µs | 72 µs | 1.44% |
| 10,000 µs | 72 µs | 0.72% |

In real firmware the interval is smoothed, so transient behaviour
is less direct than the table. LCD updates could contribute to
scan-cadence variation. This is a **credible cause**, not proof
of the exact observed flash rhythm. Confirmation requires a
hardware timing trace or owner-observed A/B trial.

## Unexpected display migration issue fixed before hardware testing

The first 16-row Beta136 proof reclaimed 7,680 bytes of linked
static RAM, but inherited a special FM synth diagnostic footer ACK
condition `if(sy==9u*BB903_STRIP_H)`. On the original 24-row
renderer the final strip begins at y=216 and that condition means
"last strip rendered". With the new 16-row renderer, the footer
at y=220..226 spans new strips 13 and 14. The stale check would
instead fire at y=144 (strip 9), prematurely acknowledging an
undrawn footer.

Beta138 now changes this check in **strip** and **combined**
only to `if(sy==(BB903_STRIPS-1u)*BB903_STRIP_H)`. Theme-only
retains the original 24-row layout. No FM peaks, WAV visualisation,
sampling state or sequencer code is changed.

The new builder writes to
`hardware/ac791n/build/beta138_fm816_mpc_ui_review/`, never
overwriting any original Beta136 review results or files. No
`.fwsc` is produced.

## Fail-closed source audit

`python3 scripts/beta138_fm816_led_lcd_audit.py`

Uses the prior authenticated FM816 native source/review hashes and
checks, for **each** in-memory theme / 16-row / combined variant,
that these 15 entire C functions remain byte-identical:
LED/input scan; page LED logic; normal main loop; audio service;
Home controls; A/B/C/FM, Bass and Drum sequence views; sampler
waveform and trim/chop editor; mixer, drum and synth renderers;
LCD-ready DMA gate; LCD strip dispatcher. USB writer and drum
boot-mount callsite counts are preserved. This gate **does not**
claim that the retained renderer will function correctly on
physical 16-row LCD geometry or prevent audible underruns.

## Suggested Mac checks (offline only)

Ensure a clean working tree before switching from your Companion
project-backup branch:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch feature/fm816-mpc-ui-review
git pull --ff-only origin feature/fm816-mpc-ui-review
python3 -m unittest discover -s tests/beta124 -q
python3 scripts/beta138_fm816_led_lcd_audit.py
python3 scripts/beta136_fm816_mpc_review.py --source-only
python3 scripts/beta136_fm816_mpc_review.py --link-review
```

Despite retaining the original `beta136_` builder filename for
old automation references, that script now produces fresh B138
source and report paths; the previous Beta136 review directory
remains unchanged. **Do not flash** any experimental results.
If any STOP is reported, preserve exact output and do not bypass it.

## Proposed hardware decision process (not yet authorised)

1. Compare B138 link RAM/code deltas with Beta136 and known-good FM816.
2. Review dirty region/status colour, FM synth footer updates, wave/chop
   editing and both Bass and A/B/C/FM/drum sequencer redraws.
3. Plan an A/B with unmodified LED logic: original FM816 vs UI-theme
   only vs 16-row screen, to see whether flicker correlates with LCD
   load. Test audio playback/multitrack recording and LED stability.
4. Only after A/B timing evidence consider a *separate* LED-scan
   modification, retaining input debouncing, audio priority, recovery
   scanning and mixer/button status. Do not blend in historical
   half-bright PWM, unsolicited GPIO refreshes or hardware timer IRQ.
5. Require independent protected firmware packaging and explicit
   owner-operated flashing with verified rollback before physical
   trials.

This audit isolates the likely shared scheduling bottleneck but
**has not yet fixed the physical LEDs**.
