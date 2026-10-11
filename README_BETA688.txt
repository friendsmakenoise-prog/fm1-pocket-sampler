FM-1 B-BOY Beta 6.8.8 / FM-1_985
FM Synth gain recalibration — SOLO FM BUS ONLY
================================================

INSTALL only after Beta6.8.7 / FM-1_984 source is installed and has successfully
built on your Mac. This ZIP does not include firmware, stock image, or toolchain.

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta688_FM_Gain_Headroom_Fader_Curve_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
bash ./scripts/build-hardware-beta688-macos.sh

EXPECTED OUTPUTS:
hardware/ac791n/build/FM1_BBoy_Hardware_Beta688.fwsc
hardware/ac791n/build/Beta688_Build_Report.txt
hardware/ac791n/build/Beta688_Preflight.txt

Upload those three before considering a flash. The pinned V15 stock,
protected boot bank, all embedded sample/voice banks and all recovery
regions are inherited and checked by the full existing build chain.

GAIN DESIGN:
- FM bus maximum level at MIXER=100 and neutral LFO is halved (-6.02 dB).
- MIXER 0..100 control remains unchanged but its FM curve is quadratic
  (more adjustment room for quieter levels).
- For example MIXER=28 is about 3.9% of the previous full-scale FM bus;
  MIXER=50 is 12.5%; MIXER=100 is 50%.
- The current FM factory patches are NOT rewritten; any clipping occurring
  inside individual six-operator voices is NOT repaired by an output trim.
- FM mute still produces full silence. Synth LFO volume modulation remains
  after the channel gain. Extreme LFO settings can raise instantaneous FM
  level relative to the nominal -6 dB trim.
- A/B/C, Bass, Drum, metronome and MASTER mixer gains are byte-for-byte
  unchanged in their C source functions by this patch.

INDEPENDENT VALIDATION:
108/108 offline tests (100 previously established plus 8 new regression tests),
compiled C mixer smoke test, and 32-bit freestanding C object link check with
no undefined math helpers. JieLi Pi32V2 full link, packer, device sound and
full-polyphony real-time test must still be performed on your Mac/device.

NEXT MUSICAL WORK:
After FM levels are confirmed, proceed with an incremental Bass voice and
anti-click pilot, then stage the broader 50-voice design bank and enhanced
independent LFO destinations. Do not treat designed presets as implemented.
