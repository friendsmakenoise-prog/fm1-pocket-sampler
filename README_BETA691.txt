B-BOY HARDWARE BETA 6.9.1 — FM-1_988
===================================
SOURCE-ONLY Mac build patch. NOT a prebuilt or hardware-validated firmware.

Requires: existing Beta6.9.0 source install on your Mac. Builds through all
inherited stock, image, factory voice, drum, sample and memory safety checks.

INSTALL (run in project checkout):
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta691_Synth_Bass_Operator_EDIT_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
  python3 -m unittest discover -s tests -p 'test_beta69*.py' -v
  bash ./scripts/build-hardware-beta691-macos.sh

EXPECTED OUTPUT (Mac only):
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta691.fwsc
  hardware/ac791n/build/Beta691_Build_Report.txt
  hardware/ac791n/build/Beta691_Preflight.txt

UPLOAD THESE THREE FILES FOR INDEPENDENT BINARY AUDIT BEFORE FLASHING.

FEATURES:
* EDIT hardware button toggles a contextual sound editor while on Synth or
  Bass main page. Press EDIT again to close. Home returns home; Play toggles
  transport as before. ENV / LFO can replace the EDIT screen.
* SELECT encoder: OP1, OP2, OP3, OP4, OP5, OP6, GLOBAL.
* Operator controls: K1 output LEVEL 0..99, K2 COARSE 0..31,
  K3 FINE 0..99, K4 DETUNE -7..+7.
* GLOBAL page: K1 ALGORITHM 1..32; K2 FEEDBACK 0..7.
  Physical ALGORITHM encoder also edits routing directly on any EDIT page.
* PRESETS encoder changes Synth 1..128 or Bass 1..10 while editing.
* Original FM-1 128x128 packed bank and existing Bass sound generation remain
  unchanged; adjustments are sparse 26-byte-once-per-preset RAM overrides.
* 128 Synth + 10 Bass independently editable, about 3.9 KB static RAM
  including working patch and dirty flags; final RAM budget checked by build.
* Edited VCED only takes effect on NEXT triggered note, preserving active
  six-operator voices, transport, FX, LFO and macro ENV behaviours.
* EDIT changes are NOT SAVED. A power cycle restores untouched stock sounds.
* Sampler EDIT and Bass/Synth SEQ EDIT are unchanged.

NOT INCLUDED:
* Per-operator four-stage DX7 envelope editing (existing ENV button continues
  to provide macro amplitude ADSR, independent of operator envelopes).
* Sample importing, recording, saving, project persistence or factory writes.
* Global pitch transpose; octave tuning is achievable via operator coarse
  ratios but is not the same as a transpose control.

IMPORTANT:
* Detune uses native DX7 VCED byte 0..14 with 7 neutral.
* Current six-op MSFA algorithm and feedback parameters are applied on NOTE-ON;
  they are not continuously updated on held notes.
* Beta6.9.0 ENV has not yet been hardware-confirmed in this conversation;
  check its operation alongside EDIT after flashing this candidate.
* Maintain known-good FM-1_980 rollback and last working FM-1_987 firmware.

VALIDATION IN PATCH AUTHORING ENVIRONMENT:
  123/123 Beta68* regressions PASS
  18/18 Beta69* ENV + EDIT regressions PASS
  C11 compiled sparse patch/data + screen/encoder smoke tests PASS
  Python syntax + shell checks PASS
  Real JieLi cross-compile, binary flash-layout audit, physical audio/CPU
  behaviour are PENDING on the user's Mac and physical FM-1.
