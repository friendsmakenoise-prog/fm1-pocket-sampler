B-BOY BETA 7.1 — STAGE B: SOURCE/FIRMWARE CAPTURE
=================================================

WHY THIS IS NECESSARY
Beta71_State_Inventory.txt confirms the 5-lane sequencer, BPM, A/B/C state and
later bb65 sequencer families in hardware/ac791n/build/beta43_src/bboy_beta43.c.
But that report lists occurrences, not the layouts or version of all the structs.
It also proves the generated source still bears FM-1_994, while your FM-1 has
advanced through Companion sample-bank firmware. We must reconcile the exact
source/firmware before building a hardware SAVE button.

WHAT THIS PATCH DOES
It reads (does not edit):
  * The existing generated bboy_beta43.c (approx. 2 MB)
  * The newest Companion firmware in ~/Documents/FM1 B-Boy/Firmware Updates
    (or a firmware path passed explicitly as --firmware)
It packages copies and a limited state-symbol report into a ZIP under the
hardware build folder. NO builds, USB communication, flash erases or writes.
It does not claim the newest built firmware was installed; YOU must confirm
that identity on the FM-1 display. Older known-good FWSC is not overwritten.

FOUR COMMANDS
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta71_StageB_Evidence_Capture_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta71_stageB_*.py' -v
bash ./scripts/run-beta71-project-stageB-macos.sh

UPLOAD
hardware/ac791n/build/Beta71_StageB_Source_And_Firmware.zip
and tell us what FM-1_xxx identity is on the screen.
If newest BUILT is not what you flashed, rerun the fourth command with:
  bash ./scripts/run-beta71-project-stageB-macos.sh --firmware "/full/path/to/installed-file.fwsc" --output "hardware/ac791n/build/Beta71_StageB_Installed_Firmware.zip"

BE CAREFUL
The output ZIP includes your firmware-embedded personal audio samples; treat
it as a private test attachment. Do NOT push the ZIP, .fwsc or source capture to
GitHub. Push the source patch scripts/tests as normal if you wish. The build/
folder is typically gitignored.

NEXT STEP
Map stable sequencer, sampler, synth, drum and mixer fields against the exact
source. Then create on-hardware RAM Save/Load integration, with independent
review of the fresh candidate before flashing. Persistent on-device saving
still requires a separate physical storage ownership/recovery decision.
