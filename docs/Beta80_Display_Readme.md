# FM-1 B-Boy Beta 8.0 — Sequencer Display Efficiency (FM-1_766)

**REVIEW ONLY — do not flash until Mac build and independent FWSC integrity audit.**

- Based strictly on the previously audited FM-1_765 generated C source; exact SHA-256 pinned.
- All LCD strips remain **240 × 24 RGB565**; the update schedule, transport marker, page layout and fonts are unchanged.
- `bb903_text()` skips text whose complete seven-row glyphs do not intersect the strip. Rendering identical RGB565 pixels is the acceptance criterion.
- Main SEQ, Bass SEQ, and Drum SEQ only iterate grid rows that intersect the current strip. All active/edit/event/ARP markers remain unchanged.
- Does **not** alter the LCD SPI/DMA driver, buffers, audio service, transport timing, project protocol, firmware storage, filters, bitcrusher, delay, or beat repeat.
- Does not claim that LCD refresh causes the reported glitches; processing time, SPI contention, and audio scheduling all remain potential sources.
- Compare identical 6-channel arrangements between FM-1_763/765 and this build; note FMUS peak on the Synth performance page and symptoms on HOME vs each SEQ page.
- Crucial: pause any physical flashing until the compiled FWSC is independently audited. Keep tested FM-1_763 for recovery. Companion needs FM-1_766 recognition before a hardware test.

## Mac build (four commands)

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta80_Display_Optimisation_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta80*.py' -v
bash ./scripts/build-beta80-display-macos.sh
```

Expected native regression suite: 10 tests OK. A Mac compiler and pinned firmware references remain required for the firmware build.

Upload one of:
- `hardware/ac791n/build/Beta80_Display_Review_Bundle.zip` on a successful guarded link.
- `hardware/ac791n/build/Beta80_Display_Resource_Diagnostic.txt` if the unchanged resource guard stops the build.

**Before any hardware test:** independently audit the actual Mac-compiled .fwsc, update Companion to recognise FM-1_766, back up the project, and retain FM-1_763 and FM-1_765 recovery images.

Test high-load audio with the SEQ A/B/C/FM/DR/BASS pages and HOME. If glitches correlate with page redraws, compare FMUS peak and transport navigation. This patch does not change LCD transfer frequency, SPI bandwidth, buffer lengths, or audio DSP.
