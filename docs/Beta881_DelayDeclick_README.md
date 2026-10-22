# FM-1 B-Boy Edition Beta 8.8.1 / FM-1_780 — Wet-only delay de-click

**SOURCE-ONLY REVIEW PATCH. KEEP FM-1_779 ON HARDWARE UNTIL AUDITED.**

## Why

The FM-1_779 delay stores one 8-bit G.711 mu-law sample per eight output frames.
Its wet return historically holds each decoded value for eight frames (zero-order
hold), causing audible steps alongside repeated sharp transients. At higher
feedback, each circulation also passes through lossy mu-law quantisation;
that deliberately gritty fading character is **not** modified.

## What exactly changes

- Between each two consecutive delayed G.711 samples, interpolate the audible
  **wet return** over eight 44.1 kHz output frames. Only output smoothing.
- **Keep feedback using the original unsmoothed `bb77_wet_hold`.** Every written
  delay-ring byte is identical to FM-1_779 for the same incoming samples, phase,
  feedback and initial state (tested with compiled native C).
- No new audio buffer; **two `int32_t` static variables = 8 bytes additional
  state**. Real linker reserves and performance must be measured on the Mac.
- Exact delay ring remains 2,560 bytes (effective rate 44.1k/8). Feedback,
  8-second tail, six FX sends, ROOM/SLAP/rhythmic controls all unchanged.
- Repeat stays removed. All samplers, 230,400-byte A/B/C ROM bank, synth,
  drums, compressor/sidechain, page LEDs, MIDI/USB, project and OTA unchanged.
- Adds one additional mu-law decode per eight output samples and a lightweight
  wet-only ramp; **physical CPU budget and sound are unverified**.

## Your four Terminal commands (Mac)

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta881_FM780_DelayDeclick_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta881*.py' -v
bash ./scripts/build-beta881-delay-declick-macos.sh
```

If it succeeds, upload:

`hardware/ac791n/build/Beta881_DelayDeclick_Review_Bundle.zip`

If the inherited memory reserve gate stops, **do not bypass it**. Return the
original error and the generated build reports. Do not install the candidate
prior to an independent SHA/identity, boot, app+RAM, sample-bank and binary
comparison audit. The existing 16 KiB application reserve remains enforced.

## Source integrity and tests

- Firmware source pinned to **exact FM-1_779 generated SHA**
  `c43381709b23cc5409d1e3b473ca7d7644b33462523182d15fb3d8c40d699cf0`.
- Target FM-1_780 C SHA is pinned in `beta881_delay_declick_controls.py`.
- Original 773 → 775 → 778 → 779 → 780 transformations verified; the build
  scopes each upstream hash to its own SHA to prevent previous wrapper issues.
- Native regression test uses an exact hash-pinned extract of the 779 G.711
  encode/decode and delay callback and compiles BOTH old and new C to confirm:
  (1) wet output steps are smaller, (2) all feedback ring bytes remain equal,
  (3) phase/transport/tail state stays equal, (4) stored-sample boundary values
  remain identical. This does not replace listening or real-time CPU tests.

## Hardware listening test (after audit approval)

1. Save the last approved FM-1_779 image for recovery.
2. ROOM/SLAP: send a rim/snare/clap transient at feedback 40–50%; listen for
   clicking at each return, and confirm bitcrushed tail character remains.
3. Repeat with 70–85% feedback to stress late repeats; also rhythmic divisions.
4. Play A/B/C/FM/Bass/Drums with compressor while delay is on. Check for new
   audio dropout, clicks, or processor overload.
5. Verify upper mixer keys no longer trigger repeat and mixer mutes work.

No device USB write, sample transfer or save-to-flash is implemented by this patch.
