# FM-1 B-Boy — Beta 7.6.1 (FM-1_760): Crusher dynamics correction

**Source-only, review-only. DO NOT FLASH until the actual Mac-compiled FWSC is independently audited.**

## Physical symptom

On FM-1_759, 100% FX2 can make FM synth notes nearly silent instead of crunchy. The previous code quantised *all* six buses against a fixed 26-bit range. At CRUSH CHARACTER=100, the rounding quantum was `1 << 21 = 2,097,152` internal units: numerous audible lower-amplitude notes become exactly zero. The old 1–8 output-frame sample hold was also comparatively subtle.

## Targeted correction

- Original per-channel FX2 wet/dry insert and UI unchanged: K1=A, K2=B, K3=C, K4=FM, SELECT=DR, ALGORITHM=BASS. GLO K3 continues to set shared CRUSH CHARACTER.
- Per-channel signal-relative quantisation uses a 24-byte six-channel peak follower, plus a current-sample guard against a prior loud transient suppressing a quieter note. It does **not** apply makeup gain or amplification.
- CRUSH CHARACTER now maps approximately to 16→4 resolution bits and 1→32 frames of sample hold. Higher values sound far more degraded; actual aliasing depends on note pitch and sample content.
- FX2=0 is bit-exact bypass, including full-scale inputs. The existing dry/wet ramp and all filter/LFO routing stay unchanged.
- No buffers, heap, float arithmetic, additional tracks, persistent project/flash writes, USB protocol changes or sample-bank changes.

## Four commands (Mac)

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta761_CrushLevel_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta761*.py' -v
bash ./scripts/build-beta761-crush-level-macos.sh
```

Expected: 10 tests OK. Upload `hardware/ac791n/build/Beta761_CrushLevel_Review_Bundle.zip` for an **independent binary/CRC/boot/sample/CPU/RAM audit before installation**. Retain working `FM-1_759` and the previous recovery FWSC. Companion v0.14.10 recognises only through 759; do not attempt Project Sync with FM-1_760 until a tested compatibility update is installed.

## Proposed listening check, only AFTER binary approval and Companion support

1. Compare a quiet FM synth note at FX2 0→100, GLO K3 character 0→100. It should remain audible but become visibly/audibly low-resolution.
2. Check DR snares and hats at 100/100 for substantial sample-hold and crunchy character, without total loss of signal.
3. Compare Bass with filter LFO on/off; the proven Bass LFO dezip must be unaffected.
4. Full six-channel arrangement, monitor CPU/performance, clicks and dropouts.

A mono bass or periodic tone can still alias, beat or partially cancel at some effective sample-rate settings: that's an intended/expected artefact rather than a guaranteed invariant level. The offline tests prove algorithmic invariants, not subjective loudness or the real hardware CPU budget.
