# FM-1 B-Boy Beta 8.7 — Dual VCA Compressor (FM-1_773)

REVIEW-ONLY source patch, based on the exact audited FM-1_772 generated source.
Do **not** flash without uploading the built review bundle for an independent binary audit.

## Design

- Two independent detector/gain states, with **one shared DSP implementation** (Music A/B/C/FM/Bass; Drum separate).
- Music normal COMP: feed-forward peak ratio nominally 2:1, with approximately 110 Hz high-pass detector; audio itself remains full band. No auto makeup gain.
- Sidechain: Music attenuation follows *selected* live/sequenced drum pad P01..P16; drum audio stays independent. Selected source is changed on the existing DUCK page using PRESETS.
- Drum COMP: independent detector, without a high-pass sidechain, to retain controllable kit transients.
- Mixer COMP: K1 Music amount; K2 Drum amount; PRESETS toggles normal / sidechain. GLO K4 also controls Music COMP.
- Drum FX and music FX remain per-track before bus compression; existing shared delay and beat-repeat remain after recombination. Click and preview are not compressed in the new route.
- When both COMP amounts are zero, the original FM-1_772 *statement-level* route is used, preserving the established sound and timing.
- No new audio buffers, DMA, flash writes, USB changes or heap. Original reserve/resource checks unchanged.
- Compressor modes are runtime-only; project-persistence format is unchanged.

## Important hardware limitations

- Sidechain uses a drum-pad *event trigger*, not an audio waveform sidechain. The selected drum pad triggers both live and sequenced hits.
- Very hot music signals may clip in the original bus before reaching COMP; no compressor can repair upstream clipping.
- Dynamic compression and new drum/music routing are not yet performance- or sound-validated on physical hardware; sample-accurate analogue-style VCA behaviour is NOT claimed.
- The COMP page intentionally shows two buses rather than six redundant channel sliders; DUCK fader amounts remain legacy UI-only, but DUCK PRESETS chooses the trigger pad.
- The old deprecated USB diagnostic commands 0x02..0x05 remain disabled by the inherited FM-1_772 performance profile.

## Mac build

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta87_DualComp_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta87*.py' -v
bash ./scripts/build-beta87-dual-comp-macos.sh
```

Upload `hardware/ac791n/build/Beta87_DualComp_Review_Bundle.zip` if successful, or `hardware/ac791n/build/Beta87_DualComp_Resource_Diagnostic.txt` on a memory-guard stop. Keep **FM-1_772** installed and available for recovery.
