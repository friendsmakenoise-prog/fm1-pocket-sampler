# Beta 8.9 — FM-1_782 FX-complete project recall (SOURCE/REVIEW ONLY)

## Why

The existing `.bboyproj` saves the complete BBP1 musical snapshot, but its
36-byte MIXER_FX section only contains five mixer levels, five mutes, 16 pad
levels and LFO control parameters. Current delay, filter, crusher, compressor,
sidechain and LFO-to-filter-routing settings were missing.

## Changes

- Extend tag 5 from **36 bytes to 78 bytes**, keeping BBP1 V1 and eight tags.
- Capture **42 bytes** of user-adjustable FX parameters: filter[6], comp[6],
  duck[6], delay-send[6], crusher[6], delay mode, feedback, crusher character,
  master compressor, duck-source pad, attack, release, dual-compressor mode,
  LFO filter routing[2][2].
- Apply strict bounds checks **before** restoring any musical state.
- Restore earlier 36-byte mixer sections; missing FX parameters are deliberately
  initialised to neutral defaults, rather than inheriting unrelated settings.
- Reset transient DSP history (delay ring, de-click interpolation, compressor
  envelope/filter poles) on a project recall; do not serialise live audio.
- The original project encoder/decoder, CRC, section count and USB protocol are
  untouched. **No flash writes, no persistent onboard saving, no USB transfer.**
- The parent 781 source, stock/boot protections and JLFS sample bank are inherited.

## Run on Mac (four commands)

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta89_FM782_FX_Recall_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta89_*.py' -v
bash ./scripts/build-beta89-fx-recall-macos.sh
```

**Upload** `hardware/ac791n/build/Beta89_FXRecall_Review_Bundle.zip` for
independent firmware/linked-RAM/boot/sample-bank verification.
**DO NOT INSTALL this firmware before that independent review.**
Keep hardware-tested **FM-1_781** available for recovery.

## Companion compatibility

The firmware patch does **not** alter the installed Mac Companion. A project
saved from FM-1_782 will include all 42 FX bytes inside `song.bbp1`, so a
Companion transfer that copies the whole BBP1 record preserves them automatically.
However, the current repository Companion's USB identity allowlist recognises
only earlier firmware versions, and its sending logic needs a compatibility
guard to prevent 782-format projects being uploaded to 781 or earlier. That is
**the next separate gate after the firmware link review**. Do not bypass the
allowlist in the meantime.

Use `python3 scripts/inspect-beta89-project-fx.py YourBeat.bboyproj` to check
whether an existing project actually has the FX-complete 78-byte payload.
This tool is read-only and doesn't contact your FM-1.

## Remaining risks/gates

- Full JieLi toolchain link can only be run on Mac and may STOP at the 16KiB
  application reserve; do not override the gate.
- 42 new static project bytes and associated validation/reset code must pass
  exact final-ELF static RAM and CPU/headroom audits.
- On-device flash persistence and flash write/erase are explicitly excluded.
- Device playback, native Companion upload/download and power-cycle behavior
  are NOT tested by the offline unit tests.
- Old projects recall musical state and reset FX to known neutral defaults.
