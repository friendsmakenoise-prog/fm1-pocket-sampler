B-BOY BETA 5.7 -- SELECTED DRUM LANE REPLACE RECORDING
=======================================================

Problem confirmed in Beta5.2's inherited source code:
  bb440_begin_take(): FIRST REC clears the entire DR bank.
  bb440_handle_key_event(): WAIT first note clears the entire DR bank.
  bb440_clear_track(DR) calls bb52_clear_all(), all 16 lanes.

Beta 5.7 changes only these TWO recording-start paths. The active DR lane is
bb52_selected_pad, dynamically 0..15, and bb52_count[pad]=0 clears only that
lane's stored events. COUNT-IN snapshots before clear. WAIT snapshots before
clear. Overdub behavior is unchanged. Explicit CLEAR TRACK stays global.

Beta5.6 and all its hardware-tested prior revisions remain untouched.
Beta57 has its own product identity FM-1_961, output file and two reports.
The full inherited build and stock provenance chain remains active, including
drum, sampler and factory preset binary checks, ELF symbol gates, boot preflight
and memory limits. No new audio DSP, UI, sound banks or transport logic.

macOS from repo root (download ZIP into ~/Downloads first):

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta57_Selected_Drum_Replace_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta57_*.py' -v
bash ./scripts/build-hardware-beta57-macos.sh

DO NOT FLASH BEFORE UPLOADING Beta57 firmware and the two reports for review.
