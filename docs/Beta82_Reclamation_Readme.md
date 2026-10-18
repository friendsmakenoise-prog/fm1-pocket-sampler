# Beta 8.2 / FM-1_768 — review-only code reclamation

**Scope**: consolidate the duplicated physical-flash READ diagnostic safety check, IRQ wrapper and fingerprint counter in the three historic USB commands 0x02 / 0x03 / 0x04. All request/response formats, constants, flash address constraints, idle/flash guards and status codes are unchanged. GET_CAPS (0x01), Project Sync (0x10–0x15), OTA and recovery are unchanged. No sound or screen changes.

This is a consolidation, **not deletion** of flash survey support. The diagnostic commands remain callable.

Compiled code-size savings and CPU usage are **not known** until Mac/JieLi link and hardware stress testing. It may be small or negative. Never bypass 16 KB application reserve or any RAM limit.

Four Mac commands:

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta82_Reclaim_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta82*.py' -v
bash ./scripts/build-beta82-reclaim-macos.sh
```

If build succeeds, upload `hardware/ac791n/build/Beta82_Reclaim_Review_Bundle.zip`. If memory gate stops, upload `hardware/ac791n/build/Beta82_Reclaim_Resource_Diagnostic.txt`. **Do not flash.** Companion must recognize FM-1_768 after independent audit, before any hardware test. Preserve FM-1_767 as working baseline.
