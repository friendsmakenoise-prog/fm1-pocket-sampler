# FM-1 B-Boy Beta 7.5.1 / FM-1_758 — Bass LFO filter de-zipper

**Source patch / REVIEW ONLY. Do not flash before independent firmware audit.**

## Why this update

FM-1_757 passed physical filter and FM LFO tests, but the Bass filter clicks/pops when its LFO route rises above zero, even with the mixer filter centred (OPEN).

Two issues were identified in the Beta75 code:

1. At OPEN, `-abs(mod)` made a cusp at each LFO zero crossing, and zero coefficient depth flipped the effect's wet target between bypass and enabled.
2. The Bass filter's 21-entry cutoff lookup coefficient jumped once per 64-sample LFO block. Audible zippering can be worse on a sustained bass note.

## What changes

- **Bass only:** Centre/OPEN filter with a nonzero active Bass filter LFO route is mapped to a smooth unipolar low-pass sweep; the filter stays active across the LFO's zero crossing.
- **Bass only:** Cutoff coefficient now slews toward its LFO-driven target **per audio sample** rather than jumping on 64-frame boundaries.
- No dynamic memory, floating-point DSP, new audio buffers, or flash-write operations.
- A/B/C/Drum/FM filters and the existing FM LFO behaviour are deliberately unchanged.
- User mixer controls, performance mutes, ARP/STEP and Project Sync are unchanged.
- Effect settings are still not persisted in transferred projects.

## Known limitations

This is an **offline-tested hypothesis**, not a confirmed hardware audio fix. Specific Bass presets could still overdrive the post-boost filter's 26-bit internal clamp; that will require further investigation if noise remains. Square/random LFO shapes intentionally jump; test SINE first. Real-time CPU and memory footprint require hardware-toolchain measurement.

Companion v0.14.8 only recognises versions through FM-1_757. **Do not install FM-1_758 until its firmware is audited and Companion compatibility is updated.** Keep FM-1_757 installed for now.

## Four Terminal commands

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta751_BassLfoDezip_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta751*.py' -v
bash ./scripts/build-beta751-bass-lfo-dezip-macos.sh
```

**Upload for independent audit:** `hardware/ac791n/build/Beta751_BassLfoDezip_Review_Bundle.zip`

## Proposed physical test after audit

1. Set Bass mixer FILTER to OPEN. Set LFO A to SINE at a slow synced rate and nonzero LFO DEPTH.
2. Increase Bass FILTER LFO ROUTE from 0 → 25 → 50 → 100 on a sustained Bass note. Listen for rhythmic clicks or zipper noise.
3. Compare with Bass FILTER manually LP or HP, then repeat on two different Bass presets with sensible Bass output gain.
4. Confirm FM filter LFO and other channel filters still behave as they did on FM-1_757; test busy sequencer for underruns.
