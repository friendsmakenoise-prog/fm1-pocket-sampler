# FM-1 B-Boy Edition — Beta 7.6 (FM-1_759)

**Review-only audio-DSP source patch. Do not flash until an independent audit of the Mac-built `.fwsc` and its resource report.**

## Purpose

First audible implementation of FX2. The filter and Bass LFO correction of the hardware-confirmed FM-1_758 are preserved. The mixer already has six FX2 level sliders; this patch wires them to a six-bus **insert** with individual wet/dry blend. DSP ordering is **source → existing filter → bitcrusher → existing final mixer**.

- **FX button:** existing quick page navigation: `FX1 DELAY` (still pending) → `FX2 CRUSH` → return to original instrument page.
- **FX2 sliders:** K1=A, K2=B, K3=C, K4=FM, SELECT=DR, ALGORITHM=BASS. 0% is exactly original unmodified signal; 100% is the maximum crushed blend.
- **MIXER → GLO → K3:** shared CRUSH CHARACTER. 0–100 maps to approximately 16–5 effective sample bits and 1–8 held output frames. Character is intentionally a simple performance macro, not independent bit-depth and sample-rate controls.
- **EDIT:** level/filter/compressor/duck navigation unchanged. Compressor, ducking, FX1 delay and beat-repeat remain UI-only.
- **Filter LFO:** existing FM and Bass routing unchanged, including FM-1_758 Bass dezip.
- **Save/sync:** no new project-format fields. FX settings are not yet saved/recalled. Companion currently needs a version allowlist update to recognise FM-1_759; do not use this new firmware for Project Sync until that update is provided and tested.

## Safety and hardware headroom

This adds six 32-bit held samples, six 16-bit wet states, six 8-bit hold counters and two one-byte shared settings (~44 B of explicit static DSP state, excluding padding/compiler changes); no audio sample buffer, dynamic allocation, floating-point math or persistent flash writes. The Mac build and linker's measured BSS/ROM figures determine actual resource cost. Real-time CPU headroom cannot be confirmed offline.

## Build — usual four Terminal commands

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta76_CrushInsert_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta76*.py' -v
bash ./scripts/build-beta76-crush-insert-macos.sh
```

Expected: `Ran 10 tests ... OK`. This runs offline tests, **not** a device installation. The launcher validates the three pinned local firmware references and passes their paths to the Python builder. Build requires the Mac's existing JieLi toolchain and pinned ancestral images.

Then upload:

`hardware/ac791n/build/Beta76_CrushInsert_Review_Bundle.zip`

No installation approval until the independently checked firmware bundle and Companion FM-1_759 compatibility gate are available. **Keep FM-1_758 installed and retain its recovery firmware.**

## Later physical test (after audit and installation)

1. With FX2 amount zero for all buses, confirm existing FM/Bass/Drums/A/B/C and filters are unchanged.
2. On FX2, raise the amount for one channel only (e.g. DR); listen for grit and confirm other channels unaffected.
3. On MIXER GLO use K3 CRUSH CHAR to vary low/high resolution and sample-hold character.
4. Play several simultaneous channels while adjusting amounts, monitoring for clicks, stutters or audio dropouts.
5. Confirm the Bass filter LFO remains smooth; test FX quick return and drum STEP.

## Inheritance

`bboy_fm758_source.c` is a byte-identical source extracted from the independently audited FM-1_758 review bundle; SHA-256 `9c4438284de0bd75517bfeffa90826cd30d7c8253862b8d1281fe65a1db3621f`. The new patch is reversible and refuses mismatched parents. No original official firmware, stock image or review-only `.fwsc` is included; the builder regenerates the candidate using the user’s Mac environment.
