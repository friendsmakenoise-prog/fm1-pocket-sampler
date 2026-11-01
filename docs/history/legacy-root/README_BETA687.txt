FM-1 B-BOY Beta 6.8.7 / FM-1_984
CONSOLIDATED BASS ARP TICK-ACCURATE PRINT — REPLACES EARLIER BETA687 ZIP
=======================================================================

IMPORTANT: Install THIS ZIP on top of the successful Beta686 / FM-1_983
source installation. Do NOT install the older Beta687_Bass_ARP_Sequencer_Print
ZIP first. If you have already installed the old Beta687 ZIP, you can still
extract this ZIP with -o to replace its builder, source patch and tests.

This is a source-only ZIP. It does not contain a firmware to flash.

From Mac Terminal:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta687_Consolidated_Tick_Accurate_Bass_ARP_Parity_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
bash ./scripts/build-hardware-beta687-macos.sh

Output (after Mac JieLi build):
hardware/ac791n/build/FM1_BBoy_Hardware_Beta687.fwsc
hardware/ac791n/build/Beta687_Build_Report.txt
hardware/ac791n/build/Beta687_Preflight.txt

Upload all three for independent audit BEFORE flashing.

CHANGES (compared to unmodified Beta686):
- Bass ARP print now owns an independent 256-event 96-PPQN tick lane, just
  like the FM Synth's event-based ARP recording, not a single step-cell note.
- Generated ARP notes and their gate durations print while recording REC/OVR.
- WAIT starts on a held chord and captures the first played ARP note.
- Printed Bass ARP plays back with the original tick timing even if a coarser
  Bass step grid is selected or ARP mode is later switched back to MONO.
- REC->OVR transitions after the initial take with ARP enabled.
- Bass Undo, Clear (including SEL current step), HALF/DOUBLE include ARP lane.
- Orange ARP markers in Bass step grid and a numeric ARP event counter.
- Normal Bass MONO press/release held-note duration remains untouched.
- Synth, A/B/C, Drums, global 96-PPQN transport, two LFOs and output DSP
  are untouched by this source overlay.

Bounded 256 printed tick events; if capacity is reached, further print notes
are ignored until an existing timestamp is overwritten or the event lane is
cleared. HALF/DOUBLE rejects a DOUBLE that would exceed 256 total ARP events.
At most one recorded Bass ARP note per tick (same limit as Synth), consistent
with the monophonic Bass engine. The FX quantise command changes mono steps;
printed ARP retains its played timing instead of being rounded to the grid.

VALIDATION: unit/static checks and host C behavioural checks only here.
Mac JieLi compile, linked binary audit, CPU performance and hardware playback
are still required. Do not flash an unreviewed package.
