FM-1 B-BOY BETA 5.6 -- LIVE FOUR-NOTE USER CHORD
=================================================

This is SOURCE ONLY. This ZIP is not firmware. DO NOT flash a candidate until
its FWSC and both reports have undergone independent review.

REQUIRES:
- Local beta55 FIX4 hardware-tested builder, as used to build FM-1_959.
- Original frozen official V15 stock reference at hardware/ac791n/reference/FM-1.fwsc.
- Working pinned JieLi toolchain on the Mac.

HOW TO INSTALL/TEST/BUILD (4 terminal commands):

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta56_4Voice_Chord_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta5[56]*.py' -v
bash ./scripts/build-hardware-beta56-macos.sh

The Python unittest glob above deliberately runs both the 5.5 and 5.6 suites.

WHAT CHANGED:
- USER chord shapes captured with SEL now admit 2, 3, or 4 notes.
- Factory MAJ7/MIN7/7 chord modes can also use their complete 4-note shapes.
- Performance panel explains 4 live voices / 2-note sequencer recording.
- Original 2-note FM sequencer recording lane is UNMODIFIED.
- Original FM four-voice DSP, output mixer, click, drums, samples and presets
  are UNMODIFIED. The complete old Beta5.5 source/stock safety chain runs first.
- Beta5.5 source, build script, firmware and rollback are not overwritten.

WHAT IS NOT CHANGED:
- No six-voice engine: that needs dedicated on-hardware CPU headroom tests.
- No four-note SEQ recording yet: existing per-step storage supports 2.
- Neither USER chords nor sequences persist through power-off.

OUTPUTS (do not flash until independently reviewed):
 hardware/ac791n/build/FM1_BBoy_Hardware_Beta56.fwsc
 hardware/ac791n/build/Beta56_Build_Report.txt
 hardware/ac791n/build/Beta56_Preflight.txt

Beta5.6 local fixture/native compiled tests have passed (6 tests), but the
macOS JieLi hardware compilation cannot be run here. Expect additional
unittest checks from the existing Beta5.5 test suite on your Mac.
