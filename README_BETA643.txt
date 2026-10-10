# FM-1 B-Boy Beta 6.4.3 — Bass Gain Staging pilot

Firmware candidate: FM-1_974. **Not compiled or flashed** in this package.
Beta 6.4.2 (FM-1_973) is the last physically-tested diagnostic baseline.
Keep Beta 6.3.1 (FM-1_970) for known-good recovery.

**Reason:** Hardware K/ON update and raw bass PK 137-151 (808 SUB) and 511 (TEST C4).
Measured pre-gain signal roughly -35 to -24 dBFS, before Bass 75% volume.

## Changes
- K4 on BASS page selects gain x1, x2, x4 (default), x8 (maximum).
- Gain applied only to bass audio bus after bass level/mute (all 6 FM voices, drums,
  sampler, USB and LED code preserved). Existing 24-bit saturation retained.
- `PK` still measures the seventh voice **before bass mute, level, and boost**.
  Consequently PK does not increase with K4; compare audible result instead.
- K4 BOOST on Bass page only; Bass Seq's K4 gate control remains unchanged.
- Bass gain resets to x4 on reboot until persistence is added.
- The five original bass patches and TEST C4 are unchanged.
- Additional app marker `BASS K4 GAIN SAFE 974` is mandatory.

## Build
```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta643_Bass_Gain_Pilot_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta643*.py' -v
bash ./scripts/build-hardware-beta643-macos.sh
```
Upload `FM1_BBoy_Hardware_Beta643.fwsc`, `Beta643_Build_Report.txt`,
`Beta643_Preflight.txt` for independent binary audit BEFORE hardware flash.

## Hardware test (after audit)
- In BASS page select TEST C4 and note raw PK; K4 to X1, X2, X4, X8 and
  listen for relative level increase without changes in PK.
- Compare 808 SUB, then test with FM six-note chord and drums together.
- Reduce K4 gain if any clipping/distortion; zero/no audio may indicate mute
  or master volume, not a need for more gain.
- Watch FMUS and timing. Do not turn amplifier volume high during x8 switching.
- This is experimental gain staging, NOT completed bass preset design.
