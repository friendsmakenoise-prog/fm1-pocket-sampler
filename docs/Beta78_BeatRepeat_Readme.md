# FM-1 B-Boy Edition — Beta 7.8 / FM-1_763

## Linker fix (2026-10-18) — `__divdi3`

The revised Beta 7.8 compiled correctly but failed at the pi32v2 linker:
`undefined reference to __divdi3` from `bb_fm_render`. The audio capture
average used **division of a 64-bit running sum by a variable 8-bit rate**.
The JieLi SDK does not supply the 64-bit signed division helper.

This second corrected patch keeps the existing 64-bit accumulator and
sample/beat timing intact but **scales the accumulator down by 8 bits
before dividing it as a 32-bit value**. The mix input is a signed 32-bit
sample and the maximum accumulation period is 255 frames, so the shifted
sum is guaranteed to fit signed 32-bit. At most one 16-bit PCM output unit
of rounding differs from the original arithmetic. The 64-bit variable
division is eliminated; no additional audio memory is needed.

The new regression tests include a clang LLVM-IR scan for signed/unsigned
64-bit division, plus numerical limits and signed rounding equivalence.
**This does not replace the full JieLi link**: build on your Mac and return
the review bundle for independent audit before flashing.

## Compile fix (2026-10-18)

The first Beta 7.8 patch referenced `bb430_page` and `BB430_PAGE_MIXER`
from the early audio callback even though both were declared later. The
JieLi compiler correctly rejected these forward references. This fixed
patch **hoists the single existing declarations** before the audio callback;
no state, numeric values, or repeat algorithms have changed. The native
regression tests now compile without supplying these identifiers themselves,
so this problem cannot be hidden by test scaffolding again.

Extract this corrected ZIP over the previous patch and rerun the four
commands. FM-1_763 remains **review-only** until independent firmware audit.

## Purpose

First **audible** momentary beat-repeat engine. The high four mixer white keys
(physical key indices 21, 23, 24 and 26) control **1/4, 1/8, 1/16, 1/32**.
Lower-key mixer mutes are unchanged; all mixer layers continue to permit repeat.

## What it does

1. Hold an upper-key repeat trigger **on the MIXER page**.
2. The next rhythmic slice is captured from the master audio immediately before
   the master volume control. Until that first slice completes, live audio
   passes through, **without an FX1 delay return**.
3. The captured slice loops while held. The normal sequencer clock never rewinds.
4. Releasing the key fades back to live audio over 64 output frames (~1.45 ms).
5. Switching to a shorter division repeats the end of the original capture;
   switching to a longer division requires a fresh capture.
6. FX-button quick entry preserves the return page; notes already held when
   entering the mixer must be released and pressed again to trigger repeat.

## Hardware trade-offs — important

- **No extra audio ring**: the existing 3,072-byte 8-bit G.711 mu-law FX1
  buffer is loaned to beat repeat. This avoids a second kilobyte-scale
  allocation when FM-1_762 has only 2,272 bytes of remaining static RAM.
- **FX1 and beat repeat are mutually exclusive during hold.** Delay tails
  are discarded when beat repeat takes over and do not resume afterward.
- **Capture-first** means quick taps shorter than the chosen rhythmic division
  may not reach looping playback. Test by holding for at least two divisions.
- Repeat fidelity is deliberately lo-fi (~5.5 kHz capture rate on short
  slices); longer slices may use a lower capture rate to retain proper musical
  duration at slower BPMs.
- Whole-master repeat includes all sources and the live mix; changes to mixer
  mutes while repeating will be heard when the hold is released.
- No changes to USB/project data, Companion sample banks, firmware flash policy,
  original bootloader, synth/bass ARPs, drum STEP or existing delay when off.

## Review-only build

From the repository root, after extracting the patch:

```bash
python3 -m unittest discover -s tests -p 'test_beta78*.py' -v
bash ./scripts/build-beta78-beat-repeat-macos.sh
```

Upload `hardware/ac791n/build/Beta78_BeatRepeat_Review_Bundle.zip` for an
**independent post-link audit**. Do **not** install FM-1_763 yet. Keep the
hardware-tested FM-1_762 as recovery. Companion v0.14.13 only recognises
through FM-1_762 and will need a compatibility update before flashing.

After the offline audit, physical tests must cover short and long repeats,
FX1 return behaviour, switch-between-rates, upper-key input ownership,
transport timing, busy six-channel audio and CPU peak/stack headroom.
