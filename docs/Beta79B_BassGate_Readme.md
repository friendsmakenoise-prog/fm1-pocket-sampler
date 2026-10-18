# Beta 7.9B / FM-1_765 — Bass note length first-stage repair

**REVIEW ONLY — DO NOT FLASH BEFORE AN INDEPENDENT AUDIT**

Rebuild from the original audited/hardware-working FM-1_763 source, not the glitching FM-1_764 ducking version. Only seven narrowly anchored edits address pending recorded Bass note duration. A/B/C, FM, sampler, synth/Bass DSP, filter, bitcrusher, delay, beat repeat, drum STEP, original sync and OTA remain unchanged. **Compression and ducking are intentionally NOT included in this stage**.

## Root cause and changes

The Bass recorder has only one pending note (bb66_rec_step/key/on_tick). A new key previously overwrote that note's timing before the earlier gate was calculated. Now the existing `bb66_key_released` finaliser is called before a new mono key replaces it, before recording stops, before transport resets its clock, and before leaving the Bass sequence page. Real key release still finalises the active note normally, including with Bass ARP enabled after the held-note started.

Existing Bass step grid is monophonic. Notes that quantise to the *same step* still cannot coexist in that step; last note wins. The firmware gate is expressed relative to the Bass note grid. Max 6400% is unchanged.

## Run from repo on Mac

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta79B_BassGate_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta79b*.py' -v
bash ./scripts/build-beta79b-bass-gate-macos.sh
```

The build is automatically stopped by inherited RAM/app/fast-code gates. If successful, upload `hardware/ac791n/build/Beta79B_BassGate_Review_Bundle.zip`; if application memory fails, upload `hardware/ac791n/build/Beta79B_BassGate_Resource_Diagnostic.txt`. In both cases keep hardware on FM-1_763 pending review.

Do not install FM-1_765 until Companion supports the identity and a separate firmware audit passes. This patch intentionally avoids any new shared compressor/sidechain implementation: audio runtime headroom must be measured and restored first.
