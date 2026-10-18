# Beta 8.3 — font and numeral code reclamation (FM-1_769)

**REVIEW ONLY. DO NOT FLASH FROM THE SOURCE ZIP.** This patch is pinned to the
independently audited, hardware-tested **FM-1_768** generated source SHA-256
`8154a29d85de9be3ba6482248a84aab14654ad65892b3108cc5d5eac13a87faa`.

## Changes

1. Replace the repeated per-character `glyph_row()` switch/arrays with a
   compact index-based **5×7 font table**. Missing J/Q/Z remain blank, as
   previously. The shared text renderer, LCD strip scheduler, glyph rasteriser,
   graphics layout and all UI page code are untouched.
2. Reuse the existing `bb682_number2()` formatter from the Bass sequencer
   and original track sequencer, removing two duplicate implementations.
   The two-digit output remains exactly the same (zero padded, modulo 100).
3. **No** changes to synth, Bass, sampler, effects, FX controls, flash writes,
   recovery, USB diagnostics or Project Sync.

Host GCC `-Os` isolated glyph C object: old **1150 bytes**, new **764 bytes**
(text+rodata), a **386-byte host-side reduction**. This is an indicative
measurement only; the AC791N toolchain is the final authority on firmware size.
The native C tests compare all 256 character values across 10 row values and
three scales, and test 100,000 numeral values. Regression package: **15 tests**.

## Mac workflow

```
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta83_Font_Number_Reclaim_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta83*.py' -v
bash ./scripts/build-beta83-reclaim-macos.sh
```

Upload `hardware/ac791n/build/Beta83_Reclaim_Review_Bundle.zip` if the build
passes. If it stops at a memory gate, upload
`hardware/ac791n/build/Beta83_Reclaim_Resource_Diagnostic.txt`.

Do not flash FM-1_769 until its *compiled binary* has passed an independent
integrity/size audit and Companion has been updated for its identity. Keep
FM-1_768 installed and the audited FM-1_767 ZIP as an additional recovery.
