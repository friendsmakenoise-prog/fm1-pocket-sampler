FM-1 B-BOY BETA 5.5 FIX4 — HOST TEST HARNESS UPDATE
===================================================

The real Beta55 FIX4 firmware built, linked, and passed outer/boot preflight.
The previous standalone 4-voice C regression harness still assumes FM-only
rendering. Restore mock 5-bus routines and account for 65% FM channel gain.

This patch updates ONLY tests/test_beta55_voice_engine.py.
It does not alter the hardware firmware, the FIX4 builder, or any DSP code.

INSTALL (from Downloads; four commands):
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta55_FIX4_Test_Harness_Patch.zip -d .
python3 scripts/install-beta55-voice-testfix.py
python3 -m unittest discover -s tests -p 'test_beta55_*.py' -v

This installation backs up the prior test. Re-run the existing hardware
build only if firmware source or configuration changes. DO NOT FLASH before
independent technical audit is complete and the host regression tests pass.
