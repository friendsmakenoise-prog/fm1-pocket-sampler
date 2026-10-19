# Beta 8.5 — Bold performance USB profile (FM-1_771, REVIEW ONLY)

Input is the exact independently audited and hardware-tested FM-1_770 generated source.

The three legacy development-only physical-flash fingerprint/page-scan probes
(`bb697_probe_service`, `bb698_scan_service`, `bb699_control_service`) are
compiled as **non-consuming stubs**. Each old function is retained in the C
source under `#else` for precise independent source reversibility and future
restoration; nothing changes their original read-only semantics when restored.

**Compatibility cost:** historical live scan commands `0x02`, `0x03`, `0x04`
will no longer answer in this performance build. The legacy storage-survey
workflows that depend on those responses require FM-1_770. This is intentional,
not a backwards-compatible USB diagnostic update.

Unchanged: `bb694_caps_service` (0x01), read-only `bb71g_gap_service`,
`bb72_sync_service` (0x10–0x15), stock OTA/boot/recovery, firmware identity,
A/B/C ROM banks, all audio/synth/sequencer/display routines, the 16KiB
minimum app space and every inherited RAM/fast-code check. **No flash/USB writes
or permissions are added.** The original source validators run with unchanged
contracts; all historical markers remain for those validators, while the
actual obsolete service bodies are excluded by the C preprocessor.

To run on Mac:

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta85_Performance_USB_Trim_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta85*.py' -v
bash ./scripts/build-beta85-perftrim-macos.sh
```

If successful, upload `hardware/ac791n/build/Beta85_PerfTrim_Review_Bundle.zip`.
If an unchanged resource guard stops, upload `hardware/ac791n/build/Beta85_PerfTrim_Resource_Diagnostic.txt`.

**NO HARDWARE FLASHING until independent compiled FWSC audit.** Keep FM-1_770
available as recovery and source reference. Companion version acceptance must
be extended only after a successful independently audited build.
