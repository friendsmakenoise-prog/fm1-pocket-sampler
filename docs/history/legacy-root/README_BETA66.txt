B-BOY HARDWARE BETA 6.6 — MUSICAL BASS SEQUENCER PARITY
====================================================
Candidate firmware identity FM-1_976. SOURCE PATCH ONLY. DO NOT FLASH THIS ZIP.
Source parent: physically auditioned Beta 6.5 (FM-1_975) with confirmed HELD/SUS.
Requires the existing local Mac checkout, complete parent builder chain, original
pinned official FM-1 V15 .fwsc and user's JieLi compiler/toolchain.

BUILD
-----
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta66_Bass_Sequencer_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta66*.py' -v
  bash ./scripts/build-hardware-beta66-macos.sh

Before flashing, upload all three for INDEPENDENT firmware-binary audit:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta66.fwsc
  hardware/ac791n/build/Beta66_Build_Report.txt
  hardware/ac791n/build/Beta66_Preflight.txt

BASS SEQUENCER CONTROLS
-----------------------
From BASS: press SEQ to open BASS SEQ, SEQ again to return.
PLAY global starts/stops; REC cycles OFF / REC (replace first pass) /
OVR (overdub) / WAIT (wait for first note) while stopped. When running,
REC toggles overdub on/off. GLO short cycles global count-in OFF/1/2 bars.
ARP button toggles global metronome click.
PRESETS encoder = Bass sequence quantise grid 1/8, 1/16, 1/32,
1/8 triplet, 1/16 triplet. ALGORITHM encoder = Bass swing 50%-75%.
SELECT knob = click division, or tool choice while tool menu open.
K1 = pattern length 1-64 steps; K2 = edit-step cursor;
K3 = global BPM; K4 = selected step's note gate 10%-6400%.
Octave DOWN = record timing FREE / CURR / QNTZ.
Octave UP = Bass pattern playback mute.
FX = post-record quantise. SELECT short = clear selected step;
SELECT long = undo last edit (unavailable during active take/count-in).
GLO long = open/close tools HALF / DOUBLE / CLEAR.
In GLO tools: turn SELECT to choose, press SELECT to execute.
CLEAR requires a second SELECT confirmation and queues to next bar
if transport playing. HALF and DOUBLE queue to next bar when playing.
While stopped and REC=OFF, playing a key on BASS SEQ enters a note into
selected step. Playing keys on BASS instrument does NOT edit pattern.
BASS instrument preset/gain/diagnostic screen is unchanged from Beta 6.5.

NOTES
-----
- Uses shared inherited 96-PPQN global transport/clock/click/count-in.
- Has its own Bass pattern/timing/undo state (does not expand the legacy
  five-track array, to avoid regressions in A/B/C/FM/DR).
- Single-note mono Bass recording: overlapping pitches at the same step
  overwrite, like any mono lane.
- Still no project storage/persistence across power cycles.
- Not a complete code merger into the generic five-track selector; BASS SEQ
  is reached from BASS just as Beta 6.5, but uses matching track controls.
- Held-note duration capture is capped to per-step gate 6400%.
- Bass preset envelopes and FX/LED engine are untouched.
- Hardware CPU, full workflow and real-time 7-voice test are pending.
- Keep Beta 6.5 and Beta 6.3.1 hardware images available for rollback.
