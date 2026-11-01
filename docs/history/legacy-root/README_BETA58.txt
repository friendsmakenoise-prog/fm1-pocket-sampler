FM-1 B-BOY HARDWARE BETA 5.8 -- SIX VOICE POLY / FMUS CPU PILOT
================================================================

STATUS: SOURCE PATCH ONLY. No prebuilt firmware. EXPERIMENTAL.
Keep your hardware-tested Beta 5.7 (FM-1_961) firmware for rollback.
Do not flash Beta 5.8 until its uploaded FWSC and reports pass independent audit.

WHAT'S NEW
----------
- Six independent 6-operator msfa voices in SYNTH POLY mode (previously four).
- Six voices use the SAME original operator DSP kernel, computed serially.
- Six bounded note slots, release-tail reuse and the existing 64-frame ramp.
- Five-voice gain approximately 2/5 and six-voice gain 1/3 before clipping;
  1-4 voice summation/headroom remains as in device-tested Beta 5.7.
- SYNTH PERFORMANCE lower legend now displays POLY6 CHORD4 SEQ2 and
  FMUS, the existing peak render time for a 256-frame audio half in us.
- Turn K1 MODE once (with keys released) to RESET the FMUS peak before
  measuring a new group. Turn back to POLY if needed.
- New build identity FM-1_962. Independently auditable stock-preflight outputs.

INTENTIONALLY UNCHANGED
-----------------------
- USER CHORD capture/playback still max four simultaneous notes.
- FM sequencer events still hold max two notes per step.
- All 16 drum sounds and independent lanes; selected-lane Replace/WAIT fix.
- A/B/C sampler sources, 128 original FM presets, five-bus mixer, click,
  LCD strip DMA, sequence timing, USB recovery and frozen stock bootloader.
- No effects, drum/preset bank modifications, pattern saving or new flash writer.

INSTALL AND BUILD ON YOUR MAC
-----------------------------
Save FM1_BBoy_Beta58_Six_Voice_CPU_Pilot_Source_Patch.zip to ~/Downloads.
Run from the repository root, with Beta5.7 sources already installed:

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta58_Six_Voice_CPU_Pilot_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta5[5678]*.py' -v
bash ./scripts/build-hardware-beta58-macos.sh

Test requirements: native C compiler and the genuine previously installed
Beta55 FIX4 builder. The new Beta58 suite must have ZERO failures and ZERO
skips on your Mac. The native test checks six simultaneous voices and
five/six-voice gain limits using the REAL rendered allocator and voice code.

SEND THESE THREE FILES FOR INDEPENDENT AUDIT BEFORE FLASHING:
hardware/ac791n/build/FM1_BBoy_Hardware_Beta58.fwsc
hardware/ac791n/build/Beta58_Build_Report.txt
hardware/ac791n/build/Beta58_Preflight.txt

CONTROLLED HARDWARE MEASUREMENT -- ONLY AFTER INDEPENDENT FLASH CLEARANCE
-------------------------------------------------------------------------
Use the SYNTH PERFORMANCE display (ARP button toggles the panel):
1) Select POLY mode with K1 and release all keys. Switch mode once and back
   to reset the FMUS peak. Note that a saved peak can be reset by K1 only.
2) Play 1, then 4, then 5, then 6 held notes as SEPARATE measurements.
   Between groups, reset peak by switching mode. Release voices fully.
3) Let the display refresh after the notes finish. If FMUS still shows the
   previous number, close/reopen the performance panel to request redraw.
4) Repeat with a busy drum pattern and A/B/C sampler activity, and several
   high-feedback factory presets. Check sound, LCD/UI response and timing.
5) Report FMUS in microseconds for each case + any crackle/stuck-note issue.

Deadline for a 256-frame half at 44.1 kHz is ~5805 us. This is the absolute
render deadline, not the safe target. For expansion with FX we prefer peak
render times below ~4060 us (~70% of the deadline). A crackle-free result
alone DOES NOT establish sufficient CPU headroom for effects.

If audio breaks up, LCD stalls or transport becomes unstable, STOP testing,
return to the previously tested Beta 5.7 firmware and report the behaviour.
