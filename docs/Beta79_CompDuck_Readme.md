# FM-1 B-Boy Edition — Beta 7.9 / FM-1_764

**REVIEW ONLY — not for flashing without compiled firmware and hardware resource audit.**

This source package is pinned to the exact FM-1_763 C source from the review bundle
used for the physical beat-repeat testing. Its reversible patch fails shut if the
baseline differs. The Mac build regenerates the complete verified historical
source lineage and checks source hashes, the JLFS package and inherited preflight.

## Audible effects

* `MIXER > EDIT > COMP`: six independent 0–100 compressor amounts for A/B/C/FM/DR/BASS.
  VCA-style feed-forward gain riding uses a ~6 ms onset/~90 ms release detector,
  a progressive ~1–3.7:1 ratio and no automatic makeup gain. With COMP=0, the audio bus is bit-identical.
* `MIXER > EDIT > DUCK`: six independent 0–100 duck depths. `PRESETS` chooses
  displayed source P01..P16. That selection passes through the existing
  `BB432_DRUM_KEY_TO_PAD` mapping, **not** the internal pad index.
* Both manually played and sequenced drum hits trigger ducking at the common
  `bb_sample_trigger` entry point. The source can trigger even when its drum
  channel is muted (deliberate ghost kick support).
* `MIXER > GLO > K4`: master compressor, 0–100. It operates **after**
  delay/beat repeat and before the master volume trim. Its DETECTOR uses a
  roughly 110 Hz high-pass sidechain and quiet full-band safety reference;
  the actual output retains full bass extension. The DR drum bus gets the
  same detector treatment to prevent kick hits repeatedly ducking its hats.
* `MIXER > GLO > PRESETS`: DUCK attack, 0–250 ms (default 10 ms).
* `MIXER > GLO > ALGORITHM`: DUCK release, 40–250 ms (default 120 ms).

## Signal flow

`source -> filter -> bitcrusher -> channel COMP + DUCK -> FX1 send ->
 mixer sum -> delay or repeat -> MASTER COMP -> master trim`

Channel dynamics use only their own signal detector. The other five buses
(A/B/C/FM/BASS) retain full-band detection, so Bass compression still reacts
to its fundamental while avoiding unintended cross-track pumping. The master compressor
includes the delay return, whereas the duck source is a pad-trigger event and
not a full audio envelope follower. Its variable envelope is one-shot and
retriggerable. No new audio buffer, sample RAM, effect send, USB service or
project schema is introduced. Compression and duck values remain UI controls;
**the project protocol does not persist the new FX parameters**.

The high-pass sidechain is updated per sample without division; gain
detector/control is computed once per 64 rendered output frames to
limit CPU work; the per-sample processing path uses only multiply/shift.
There is no new 64-bit division (JieLi `__divdi3` is unavailable).

## Caveats and checks

* Physical audio/CPU/stack and memory use are not yet measured. Verify the
  generated Mac review bundle before flashing. Preserve FM-1_763 for recovery.
* Suggested listening: kick P01 sidechains Bass/B; check a sustained deep
  Bass line alone at master COMP 50 versus bright hats at master COMP 50;
  COMP A/B/C separately;
  MASTER COMP after a busy six-channel repeat+delay arrangement.
* With COMP/DUCK at 0 everything should sound exactly as FM-1_763.
* There is no compressor auto-makeup boost and this is not a true peak
  limiter or lookahead compressor. If the summed signal is already clipping
  *before* master dynamics, lower channel levels; no detector can undo
  distortion previously introduced by clipping.
* Companion v0.14.14 recognises firmware only through FM-1_763; it will need a
  FM-1_764 allowlist update after the compiled firmware passes review.

## macOS: four commands

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta79_VCA_CompDuck_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta79*.py' -v
bash ./scripts/build-beta79-comp-duck-macos.sh
```

Upload `hardware/ac791n/build/Beta79_CompDuck_Review_Bundle.zip`
for an independent compiled firmware, recovery and memory audit before flashing.
