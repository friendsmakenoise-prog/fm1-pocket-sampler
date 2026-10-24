# FM-1 B-Boy Beta 8.9 / FM-1_782 — build hand-off FIX1 (review only)

**STOP: The previously generated `Beta89_FXRecall_Review_Bundle.zip` must NOT be installed.**
Its main C source AND `bb71_stage_d.c` are byte-for-byte identical to the
independently reviewed FM-1_781 bundle; it has no `BB89 FULL FX PROJECT RECALL 782`
linked marker. Its FWSC has only 17 changed bytes (product ID digits and dependent
checksums). The inherited 8.8.2 build report was never replaced by the Beta 8.9
report. Successful *outer boot preflight* does not establish a feature build.

## Fix

- Previously: `build_beta89_fx_recall.py` hooked `SEED['build_app']`. This did
  not put the new snapshot include into the final image in the uploaded build.
- Now: hook **`build_beta721_musical_sync.regen`**, which the inherited
  `build_beta86_gaptrim` wrapper captures and calls **during source
  materialisation, after protected Stage D copy and before compilation**.
- Parent project source files are never modified. The exact already-tested
  FX source transform and reverse transform remain hash-pinned.
- After the full JieLi build, require the unique FX feature marker **inside
  the linked FWSC app**. Check both the generated include SHA and all existing
  important DSP/snapshot markers. Reject a second regeneration call.
- On ANY exception, remove invalid/stale candidate FWSC, report, preflight,
  and review bundle, rather than leaving outputs that appear installable.
- Finally reopen the published ZIP and verify it contains the exact linked
  FWSC, actual patched Stage D include, and updated build report.

**No firmware build or hardware test has been performed in this environment.**
The complete JieLi chain, static RAM and app memory gates still run on the Mac.
An independent binary resource audit is mandatory after the corrected build.
The Mac Companion identity whitelist is NOT updated in this patch; no project
USB transfers on FM-1_782 until separately tested.

## Use (same four-command workflow)

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta89_FM782_FX_Recall_Builder_FIX1.zip
python3 -m unittest discover -s tests -p 'test_beta89_*.py' -v
bash ./scripts/build-beta89-fx-recall-macos.sh
```

Upload `hardware/ac791n/build/Beta89_FXRecall_Review_Bundle.zip`, only if the
terminal explicitly prints `Linked FX marker: EXACTLY ONE — PASS`.
Keep **FM-1_781 installed** and available as the hardware recovery baseline.
