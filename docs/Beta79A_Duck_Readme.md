# Beta 7.9A / FM-1_764 — guarded compact ducking trials

This release **does not contain a flashable firmware**. Use only to compile a
source-pinned candidate from hardware-tested FM-1_763. The only supplied source
modification is the pad-triggered six-bus DUCK DSP; COMP is still UI-only.

The previous Mac reports measured application free bytes: original duck-only
16284, forced noinline 16248, 8-bit cached envelope 16176. The mandatory minimum
is 16384. RAM and fast code were within budgets throughout.

This experimental package tests three deliberately different compact DSP
profiles with the **actual JieLi linker**, stopping at the first one passing the
original unmodified app/RAM/fast-code gates. Each variant is strictly
reversible to the pinned FM-1_763 source. None adds an audio buffer or flash writes.

1. `cached`: 8-bit musical envelope; calculates six gains every 64 frames
   so per-sample CPU cost is lower; may use more code and 6 bytes extra RAM.
2. `mini`: same musical envelope but computes per-channel attenuation on each
   audio sample, smaller state but more CPU load.
3. `punch`: cached envelope with simpler attenuation curve, up to ~14 dB rather
   than ~18 dB peak duck, if the more expensive formula cannot fit.

All retain 16 displayed pad source choices, six DUCK amounts, global adjustable
attack/release, exact DUCK-off bypass and existing filters/delay/beat-repeat.
No compressor DSP yet, no makeup gain. A passing resource gate isn't a complete
runtime CPU, memory stack or audio quality validation.

## Mac commands

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta79A_Duck_Guarded_Profiles_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta79a*.py' -v
bash ./scripts/build-beta79a-duck-macos.sh
```

**If a profile links within the existing reserve**, upload:
`hardware/ac791n/build/Beta79A_Duck_Review_Bundle.zip` and
`hardware/ac791n/build/Beta79A_Duck_Profiles_Resource_Summary.txt`.
**If all profiles fail the guard**, upload only:
`hardware/ac791n/build/Beta79A_Duck_Profiles_Resource_Summary.txt`.
**If a different error occurs**, upload summary and specific profile log.
Keep FM-1_763 installed until compiled FWSC audit and later hardware test.
