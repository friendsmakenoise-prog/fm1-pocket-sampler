# FM-1 B-Boy Beta 8.9.5 / FM-1_784 — Stage M pre-compile source hook FIX2

## Error corrected

Earlier Stage M called `SEED['build_app']` with a diagnostic wrapper and expected
`bboy_beta43.c` to have been regenerated already. In the inherited JieLi build,
source regeneration happens **inside** `build_app`, so the wrapper stopped with
`STOP: FM-1_784 main source was not generated/verified`.

The correction removes the late `build_app` wrapper entirely. It now wraps the
inherited Beta86 `gaptrim.patch_gap` and `gaptrim.shadow_gap` operations. These
execute during *source regeneration, before the compiler and linker*. The old
Stage G read service is first checked against its exact pinned SHA, the Stage M
read-only changes are made exactly once, and the unchanged original is obtained
from the reverse operation used by the inherited audit. The hook is restored in
`finally` even if the build stops.

A separate inherited Stage86 linked audit still requires the original string
`BBOY GAP READONLY 71 STAGE G`. The revised Stage M retains that marker and adds
`BBOY FULL FLASH READ ONLY 895` as a second, independent linked marker. Both must
appear exactly once in the final FWSC. The amended diagnostic service digest is
`76588729b058ffb34976f998df2207c062b410cd1ba748ac04dbb86f8b449218`.

No change to flash read primitive, full-flash address bounds, SysEx protocol,
recovery-mode check, write/erase gates, A/B/C banks, FX, sample or sequencer code.
No new device access in the build. No firmware may be installed from this patch
without independent linker/memory/boot and binary review.

## Four commands, run in macOS Terminal

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta895_StageM_Precompile_Hook_FIX2.zip
python3 -m unittest discover -s tests -p 'test_beta895_fullflash_diagnostic.py' -v
bash ./scripts/build-beta895-fullflash-macos.sh
```

The same pinned original V15, FM-1_998 and FM-1_999 references are passed by
the Mac launcher, as in the already verified FM-1_783 toolchain. This is a
**review-only offline build**. Do not use the FM-1, recovery modes, USB, flash,
M-UPGRADE or Companion while running these commands.

If compilation and inherited gates pass, upload the following for independent review:

- `hardware/ac791n/build/Beta895_FullFlash_ReadOnly_Build_Report.txt`
- `hardware/ac791n/build/Beta895_FullFlash_ReadOnly_Preflight.txt`
- `hardware/ac791n/build/Beta895_FullFlash_ReadOnly_Review_Bundle.zip`

If the builder reports STOP, return the exact message instead. In particular,
do not reduce the inherited 16-KiB app reserve or RAM limits just to fit the
full-flash diagnostic. Keep known-working FM-1_783 + Companion v0.14.30 and
saved `.bboyproj` backups unchanged.

## Offline validation already performed

18 synthetic/framing/source regressions pass. The main 2 MiB C source fixture
was reconstructed from the exact audited FM-1_781 input through FM-1_783 and
Stage M FM-1_784; all expected SHA hashes and reverse edits passed. The Stage G
reader fixture reverses byte-for-byte to the audited original, preserving the
inherited Stage86 marker. Actual JieLi compilation, app/RAM fit, on-device
behaviour and complete flash dump remain **unverified until your Mac build**.
