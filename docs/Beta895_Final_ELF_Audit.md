# FM-1 B-Boy Beta 8.9.5 / FM-1_784 — Independent Final ELF Audit

This is a **separate, read-only Mac-side resource audit** of the FM-1_784 diagnostic candidate produced by the Stage M Fix 2 builder. It never runs a firmware build, opens MIDI or USB, or sends any command to the FM-1. It does not install or authorise firmware flashing.

It verifies the exact FM-1_784 firmware, the known-good FM-1_783 baseline and generated source hashes; protected stock boot, OTA, JLFS VM, USB and A/B/C sample bank; the full ELF-to-FWSC relationship; exact application free tail; linked static and fast-code RAM; and the limited read-only service. The rebuilt raw application must differ from the packaged FWSC only by two eight-character firmware IDs, the established 13-byte historical caption removal, and the verified A/B/C sample bank carry.

From the repository root after applying this ZIP:

```bash
python3 -m unittest discover -s tests -p 'test_beta895_final_elf.py' -v
python3 ./scripts/report-beta895-final-elf.py
```

Send only `hardware/ac791n/build/Beta895_Final_Linked_ELF_Audit.txt`. Keep FM-1_783 flashed and continue using Companion v0.14.30. If the audit stops, **do not override the check** or flash FM-1_784. The remaining review must include hardware recovery-screen/MIDI operation and real physical flash read consistency, with user backup before any change.

The 16 KiB reserve is the original app-budget gate, not nonvolatile project storage. Storage ownership remains unproven.
