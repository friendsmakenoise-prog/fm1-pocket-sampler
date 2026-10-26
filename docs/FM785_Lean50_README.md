# FM-1 B-Boy — Lean50 optimization candidate, FM-1_785

This is an **offline source patch and guarded JieLi REVIEW BUILD**, not a flashable
release. FM-1_784 remains the physically installed temporary Stage M diagnostic
until a later independently checked performance release is approved.

## Optimization

- Select 50 original factory FM voice records from the existing 128-voice bank.
- Keep the **original preset ID numbers** (00..127) in BBP1 project files;
  no silent renumbering of songs. Encoder skips omitted IDs.
- Factory ROM payload 16,384 -> 6,400 bytes (9,984 bytes raw saving).
- Per-preset FM edit/dirty buffers 3,456 -> 1,350 bytes (2,106 static RAM saving).
- Original 8 engineering voices and 5 old DX test voices are no longer referenced
  by the runtime selector; the linker is expected to omit them if possible.
- Bass's ten dedicated FM presets are unchanged.
- Legacy 0x02, 0x03, 0x04 scan commands already have their bodies compiled out
  with `BBOY_PERFORMANCE_DIAGNOSTICS_DISABLED = 1`. They are not a 10-KiB win.
- Stage M 0x06 full flash scan is absent from the performance source as before.
- Audio banks A/B/C, 6 FM voices, mixer/FX, sample chops, MIDI project transfer,
  recovery and stock OTA routines are inherited without intentional changes.

## Compatibility note

Original preset IDs remain stable **only for the 50 retained factory sounds**.
Old `.bboyproj` projects referencing other original patch IDs must NOT be
silently mapped to a different sound. The firmware validator refuses those
projects *before touching the current musical state*. Keep original backups
and FM-1_783 / FM-1_784-compatible Companion exports to restore/remap such
projects later; do not discard the original 128-voice firmware.

Curated retained IDs (zero based): 0-15 (piano/organ/synth lead/pad),
32-47 (guitar/distortion guitar/bass/synth bass), 64-71 (brass/woodwind/
string/voice), plus 98,100,105,106,109,110,113,114,115,117 (character FX
and percussion voices). Bass's own 10 presets are independent.

## Mac workflow

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_FM785_Lean50_Optimization_SOURCE.zip
python3 -m unittest discover -s tests -p 'test_beta897_lean50.py' -v
bash ./scripts/build-beta897-lean50-macos.sh
```

Send the resulting `hardware/ac791n/build/Beta897_FM785_Lean50_Review_Bundle.zip`
for linked ELF/RAM/app safety checks; do NOT install it yet. The release must
include any necessary Companion firmware identity support. The user has **not**
installed FM-1_785 before; therefore it is valid to keep this ID as the next
candidate. If they install another _785 image first, choose _786 instead.

Physical project persistence remains disabled until a legitimate NOR region
and safe updater behavior have been established.
