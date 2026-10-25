# FM-1 B-Boy Beta 8.9.5 / FM-1_784 — Stage M launcher FIX1

This small patch fixes the **launcher only**. The original Stage M source-only archive was missing the required `--stock`, `--reference998` and `--reference999` CLI arguments, which are parsed in the inherited Beta 7.2.1 build chain. The new shell launcher passes the same pinned references as the previously working FM-1_783 builder.

No changes to Stage M diagnostic source, FX, sound banks, stock firmware, or flash-update safety gates. The child builder still independently verifies the exact expected reference hashes before build. The script refuses missing reference files. It does NOT connect to the FM-1 or flash firmware.

On macOS, run:

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta895_StageM_Launcher_FIX1.zip
python3 -m unittest discover -s tests -p 'test_beta895_launcher_fix.py' -v
bash ./scripts/build-beta895-fullflash-macos.sh
```

If any of the three default reference locations are missing, you may point to already existing, audited files using `FM1_STOCK_V15`, `FM1_BBOY_998`, `FM1_BBOY_999` environment variables. Do not substitute newer reference versions: SHA-256 checks are mandatory and reject them.

**REVIEW ONLY — NO HARDWARE INSTALLATION.** Successful outputs, if generated, remain under `hardware/ac791n/build/` and must undergo independent post-link and resource review before any physical use.
