# B-BOY Beta 8.7.2 / FM-1_776 — CHOP BOUNDS + STATUS LEDs

**REVIEW ONLY. DO NOT FLASH UNTIL INDEPENDENT COMPILATION/BINARY AUDIT.**

Exactly pinned and reversible source transform over FM-1_775. Inherits its stronger two-bus
compressor and pinned FM-1_774 *Hit or Miss* A/B/C sample bank. No Project Sync, OTA,
bootloader, audio engine or DSP control changes.

- Live, SEQ audition/recording and SEQ playback check each track's real active chop count.
  Stale 24-way boundaries after manual recutting are retired. Already-recorded events
  outside the newly active chop count are ignored, not erased.
- The six mixer channel mute keys now show **FULL ON for audible, OFF for muted**.
- Usable panel controls receive half brightness (half LED scan dwell); active controls
  retain full dwell. This is a per-column scan subphase, NOT a metronomic blinking cycle,
  and it adds no wait time to the existing scan.
- Every page recomputes the LED pattern to prevent stale states bleeding across pages.
- Existing adaptive foreground LED scan remains intact: a full elimination of
  beat-correlated flicker during heavy screen/audio load cannot be guaranteed without
  measuring real hardware or changing to a dedicated timer scan, which we deliberately avoid.
- On FM-1_776, only the JieLi toolchain can establish resulting code/RAM margin;
  inherited 16KB and RAM safety gates are NOT relaxed.

## Mac build
```
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta872_Chop_LED_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta872*.py' -v
bash ./scripts/build-beta872-chop-led-macos.sh
```

Upload `hardware/ac791n/build/Beta872_ChopLED_Review_Bundle.zip` or
`hardware/ac791n/build/Beta872_ChopLED_Resource_Diagnostic.txt` on guard failure.
Keep FM-1_775 installed as recovery; Companion version support comes AFTER binary audit.

## Build fix for JieLi undeclared `bb40_active_slices`
This reissued ZIP relocates the variable declaration ahead of the early chop
trigger; no duplicate storage, audio DSP, ROM/sample, LED timing, or menu edits.
The compiler now has a native C regression test for the original failure.
Run the same four build commands as before. Firmware remains review-only.
