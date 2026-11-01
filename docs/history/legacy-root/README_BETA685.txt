FM-1 B-BOY BETA 6.8.5 -- BASS SEQUENCER LIVE STATUS REFRESH
============================================================
Firmware candidate: FM-1_982 (requires Mac JieLi build, then independent audit)
Parent: FM-1_981 / Beta6.8.4, hardware-tested Bass MONO/ARP and LEDs.
Known protected rollback: FM-1_980 / Beta6.8.3 (DO NOT OVERWRITE).

ISSUE REPRODUCED
----------------
In the Bass sequencer, click/metronome changes made with ARP and count-in
changes made with GLO are reflected in internal state immediately, but the
lower display rows do not update until PLAY/STOP or another page redraw.

Confirmed root cause in inherited 4.3.1/4.4 source:
  bb440_toggle_click() -> bb431_seq_mark(BB440_INFO_MASK)
  bb440_cycle_countin() -> bb431_seq_mark(BB440_INFO_MASK)
  bb431_seq_mark() exits unless bb430_page == BB430_PAGE_SEQ.
The Bass sequencer is BB65_PAGE_BASS_SEQ, not BB430_PAGE_SEQ.

FIX: In bb66_buttons() ONLY, immediately after the two existing shared state
functions run, add bb903_mark((uint16_t)BB440_INFO_MASK). The mask 0x0381
refreshes top/info strips, including Bass status y=174,190,206,222;
not the step grid. No shared function, DSP, timing, sequencer data, LED
scan or other page changed. The GLO short-release guard is preserved.

Contains exactly FIVE files:
  hardware/ac791n/tools/beta685_bass_status_refresh.py
  hardware/ac791n/tools/build_beta685.py
  scripts/build-hardware-beta685-macos.sh
  tests/test_beta685_bass_status.py
  README_BETA685.txt

RUN ON MAC (after saving ZIP to Downloads)
------------------------------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta685_Bass_Sequencer_Status_Refresh_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
bash ./scripts/build-hardware-beta685-macos.sh

Expected build outputs:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta685.fwsc
  hardware/ac791n/build/Beta685_Build_Report.txt
  hardware/ac791n/build/Beta685_Preflight.txt

STOP: Do not flash before independent review of those three files.

HARDWARE CHECK AFTER APPROVAL
------------------------------
1. Bass -> SEQ. Stop playback. Press ARP: CLK ON / CLK OFF updates without PLAY.
2. GLO short press: CI count-in changes immediately without PLAY.
3. Play and stop: header and bottom row stay synchronised.
4. Check click and count-in on Sample A and Drum lanes still update normally.
5. Test Bass ARP Performance page separately (ARP opens panel from main Bass).

No 50-preset bank, anti-click audio work, or FX added in this UI hotfix.
