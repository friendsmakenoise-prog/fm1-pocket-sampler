# Beta 8.6 — Performance NOR-gap backup trim — REVIEW ONLY

This profile builds **FM-1_772** from the exact audited, hardware-tested FM-1_771 source. It further retires the legacy *read-only gap backup* USB request `0x05` used exclusively for 16 KiB Stage G NOR investigations. **It does not create new storage capacity.**

Previously retired requests `0x02`, `0x03`, and `0x04` stay disabled. The complete original source of `bb71g_gap_service()` is retained under a reversible preprocessor guard; the linked function returns zero, allowing normal USB fallback. Its original compiled audit marker stays present for inherited validation.

**Remain enabled:** device identity, GET_CAPS `0x01`, Project Sync `0x10` through `0x15`, OTA recovery, original read/write safety restrictions, A/B/C sampler, FM/Bass and sequencers, all DSP, screen rendering and delay/beat repeat. No LCD refresh or CPU scheduling changes.

**Trade-off:** the old gap-backup diagnostics require returning to a development firmware such as FM-1_770. No app feature depends on these retired survey functions in the ordinary Companion workflow; offline integrity does not substitute for a live Project Sync test.

Safety: the inherited stock reference pins, exact source hashes, original 16 KiB application reserve, RAM/fast-code limits and firmware preflight remain unchanged. Build is review-only and must be uploaded for independent binary audit **before** installation.

The actual memory saving is unknown until JieLi links the complete app. The 2,240 bytes static RAM headroom are not expected to change, but must be measured.

Your four commands:
```
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta86_GapTrim_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta86*.py' -v
bash ./scripts/build-beta86-gaptrim-macos.sh
```

On success upload `hardware/ac791n/build/Beta86_GapTrim_Review_Bundle.zip`.
If blocked upload `hardware/ac791n/build/Beta86_GapTrim_Resource_Diagnostic.txt`. Keep FM-1_771 installed.
