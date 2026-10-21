# B-BOY Beta 8.7.4 / FM-1_778 — CHOP FIX + SOLID LED STATUS — REVIEW-ONLY

Optimised re-build after original FM-1_778 used 580 bytes and left only 28 bytes discretionary space. **The compact map still needs a JieLi build; do not flash either version until sufficient headroom is confirmed.**

Starting source and audio/LED timing is **the independently audited FM-1_775**.

**Includes:**
- Bounds on live/manual chop, SEQ audition/recording, and SEQ playback on parked A/B/C tracks; out-of-range old events ignored, not erased.
- Reset stale slice boundaries when beginning a new manual chop layout.
- The post-775 *page-specific available-control indicators*: page-relevant HOME/PLAY/EDIT/REC/SEQ/FX/ARP/GLO/SEL/OCT buttons light according to the selected page; active status indications retained.
- Mixer keys: **lit = channel audible; off = channel muted**, including Bass.
- Selected sample track and sampler-manual REC status mapping.

**Deliberately excluded:**
- No FM-1_776 two-phase half-glow PWM, dim mask, additional LED pulse logic or adaptive scan alteration.
- No FM-1_777 LED-only refresh, audio-service hooks, interrupts or foreground scheduling changes.
- Therefore **available and active buttons use the same ordinary ON brightness**. Half-bright is not possible without another proven dimming strategy.
- No change to FM-1_775 LED scan frequency/dwell or key matrix scan.
- Beat repeat is **retained** for this version; removal is a separate, independently measured candidate.

The patch uses 13 source edits: 9 chop/bounds and 4 isolated LED *status/mapping* changes. Page availability uses a compact per-page button bitmask rather than repeated branches.. All reverse exactly back to FM-1_775; compressor, ROM A/B/C sample base and Project Sync unchanged.

## Build and verify on the Mac
```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta874_FM778_Chop_LED_Status_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta878*.py' -v
bash ./scripts/build-beta878-chop-only-macos.sh
```
Success: upload `hardware/ac791n/build/Beta878_ChopOnly_Review_Bundle.zip`.
On memory gate stop: upload `hardware/ac791n/build/Beta878_ChopOnly_Resource_Diagnostic.txt`.

**REVIEW ONLY, DO NOT FLASH until independent binary/resource/protected-bank audit.** Preserve the original 16 KB app reserve, RAM limits, OTA preflight and FM-1_775 hardware recovery image.
