# Beta 7.4.1 — DUCK source visibility (FM-1_756, SOURCE / REVIEW ONLY)

**Purpose:** Retain Beta 7.4 / FM-1_755 hardware-tested mixer navigation and show the selected drum-trigger sidechain source on the DUCK layer, using the desktop's PRESETS→pad-source workflow. NO audible duck DSP has been implemented yet. Source selection and slider values are currently volatile UI state.

- MIXER → EDIT → DUCK. Turn PRESETS to choose **P01 KICK, P02 SNARE, ... P16 THUMBS**, in *playable key order* (not internal ROM asset indices).
- The six K1/K2/K3/K4/SELECT/ALGORITHM controls still independently adjust A/B/C/FM/DR/BASS DUCK amount.
- PRESETS source selection wraps and handles more than one encoder detent, both directions.
- The chosen pad label remains visible while the DUCK layer is open. Momentary high-key REPEAT selection is still shown when active. Existing lower-key mutes remain unchanged.
- FILTER, COMP, DELAY, CRUSH, MASTER, LFO, STEP/WAIT/OVR/REC, all audio rendering, USB Project Sync and sample bank handling remain unchanged.
- No new flash writes or persistent project fields. The selected source is NOT yet transferred to Companion or saved across power cycles.
- When DSP is added, its pad event must be compared against `BB432_DRUM_KEY_TO_PAD[bb74_duck_source]` (source is indexed by *visible drum key order*).

## Build on Mac (four commands)

Save the ZIP to Downloads and run:

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta741_DuckSource_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta741*.py' -v
bash ./scripts/build-beta741-duck-source-macos.sh
```

The first eight targeted tests should finish with `Ran 8 tests ... OK`. The builder calls the existing inherited JieLi toolchain, requires the three pinned Mac firmware references, independently audited 754 AND 755 source fingerprints, and performs all inherited protected-boot and bank checks.

The builder should produce:

`hardware/ac791n/build/Beta741_DuckSource_Review_Bundle.zip`

Upload this review bundle for independent compiled-binary and resource audit **before flashing**.

**Compatibility:** Companion v0.14.6 explicitly recognises through FM-1_755 only. A separately validated Companion compatibility update is required before running FM-1_756 with Project Sync. Until then, leave your currently working firmware installed.

The GitHub desktop synth is the FX interface reference. The macOS Companion is a separate WAV editor / project transfer utility and is not modified by this source patch.
