# FM-1 B-BOY — Beta 7.9A / FM-1_764 (review only)

**This is a staged solution to the measured 720-byte APPLICATION reserve failure in the original 7.9 draft.** The original full compressor-plus-ducking FM-1_764 draft is NOT safe to install and is NOT included in this archive. No memory limits are modified.

The revised FM-1_764 implements **pad-triggered ducking first**, with six independent mixer DUCK amounts and the displayed P01..P16 drum source selection. Both sequenced and live drum pad events enter the same path. Duck attack and release use compact 64-frame **exponential approximations**, so their knob values affect the envelope but are not exact millisecond timings. Unselected pads do not duck. DUCK=0 is a bit-identical bypass. Feedback in the delay and the shared beat-repeat buffer are not changed.

**DEFERRED:** All six channel COMP sliders and the MASTER COMP slider are still UI controls only; **no compressor DSP is applied** in this stage. The planned low-end-aware VCA compression is deliberately deferred so it can be evaluated on its own when there is enough application room. Do not infer that the UI COMP amount compresses audio in this version.

Source is strictly pinned to FM-1_763 SHA-256 `e29b516dfe39d64d1b78eb4a2e7c3279978d8f3e9d30c0a6d6d2029e26d346aa`, and the generated FM-1_764 source is fully reversible to that exact parent. Parent firmware protection and compiler memory gates are intact. Do not flash before an independent compiled firmware audit, including boot, OTA, JLFS, A/B/C banks and RAM/app-space metrics. Retain working FM-1_763.

## Diagnostic reference

User's original Beta79 resource report:
- 15,664 app bytes free versus a mandatory 16,384 minimum (720 bytes short).
- 96,160 of 98,304 static RAM bytes used, PASS.
- 2,784 of 24,576 fast RAM bytes used, PASS.

The source patch is **smaller by design**, but there is NO CLAIM that the new firmware fits until Mac compiles it. On a failed resource gate, `hardware/ac791n/build/Beta79A_Duck_Resource_Diagnostic.txt` is generated automatically. Please upload it. If compilation succeeds, upload `hardware/ac791n/build/Beta79A_Duck_Review_Bundle.zip` instead.

## Mac four commands

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta79A_Duck_First_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta79a*.py' -v
bash ./scripts/build-beta79a-duck-macos.sh
```

Companion v0.14.14 only recognises firmware through FM-1_763. Do not flash FM-1_764 until Companion compatibility is updated after the independent binary audit.
