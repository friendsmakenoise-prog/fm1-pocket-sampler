B-BOY FM-1 / BETA 5.5 FIX3 (FM-1_959)
====================================
This ZIP contains a conservative installer and four regression tests.
It requires the exact Beta 5.5 FIX2 builder currently committed to GitHub
(Git blob 1b1a053b44d6e73a88747a115e05b711cb968686).

INSTALL (four Terminal lines, ZIP saved in ~/Downloads):

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta55_Source_Patch_FIX3.zip -d .
python3 scripts/install-beta55-fix3.py && python3 -m unittest discover -s tests -p 'test_beta55_*.py' -v
bash ./scripts/build-hardware-beta55-macos.sh

The installer changes only hardware/ac791n/tools/build_beta55.py, preserving
its FIX2 copy at hardware/ac791n/tools/build_beta55.py.before_fix3.
It adds a KEEP rule for the original bb_fm_note_on section in the GENERATED
Beta 5.5 app.ld after inherited source validation, before linking. Existing
post-link anchor checks are NOT weakened or bypassed.

NOT TESTED ON JIELI HARDWARE: do not flash any new .fwsc until firmware,
preflight and build report have been independently reviewed.
