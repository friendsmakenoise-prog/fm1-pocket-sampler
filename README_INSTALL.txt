FM-1 B-Boy Edition — Hardware Beta 4.9 — Source Patch FIX5
=========================================================

This ZIP overlays your existing Mac repo, which already has Beta 4.8 FIX5.
It fixes live CHORD notes not being recorded as a chord into the FM sequencer.
It changes the uploader/app identity from FM-1_950 to FM-1_951. The ARP, chord recording and factory banks remain unchanged.

SAME FOUR TERMINAL COMMANDS:

cd ~/Documents/GitHub/fm1-pocket-sampler

unzip -o ~/Downloads/FM1_BBoy_Beta49_Source_Patch_FIX5.zip -d .

python3 -m unittest discover -s tests -p 'test_beta49_*.py' -v

bash ./scripts/build-hardware-beta49-macos.sh

AFTER BUILD, UPLOAD ALL THREE FILES FOR INDEPENDENT REVIEW:

hardware/ac791n/build/FM1_BBoy_Hardware_Beta49.fwsc
hardware/ac791n/build/Beta49_Build_Report.txt
hardware/ac791n/build/Beta49_Preflight.txt

TEST AFTER REVIEW AND FLASH:
- SYNTH performance panel: K1 CHORD / K2 MAJOR, record one held key on FM.
- Replay: hear the same two notes, not just the root.
- Record from both FM SEQ and SYNTH view.
- Try stopped step-entry and WAIT recording, then ARP recording regression.

Keep verified Beta 4.9 (FIX3 build) and Beta 4.8 as recovery candidates.
Do not flash FIX5 firmware until binary, build report and stock preflight verified.
