FM-1 B-BOY EDITION HARDWARE BETA 4.9 — SYNTH PERFORMANCE
======================================================

This is a SOURCE-ONLY patch for the user's existing GitHub repo. Do not
flash a firmware file until the three output files have been independently
checked. Beta 4.8 (FM-1_949) remains the known-good recovery baseline.

From macOS Terminal, after downloading the ZIP to ~/Downloads:

cd ~/Documents/GitHub/fm1-pocket-sampler

unzip -o ~/Downloads/FM1_BBoy_Beta49_Source_Patch.zip -d .

python3 -m unittest discover -s tests -p 'test_beta49_*.py' -v

bash ./scripts/build-hardware-beta49-macos.sh

Then upload these EXACT THREE files:

hardware/ac791n/build/FM1_BBoy_Hardware_Beta49.fwsc
hardware/ac791n/build/Beta49_Build_Report.txt
hardware/ac791n/build/Beta49_Preflight.txt

DESKTOP PERFORMANCE CONTROLS ON HARDWARE
---------------------------------------
From SYNTH, press ARP to show/hide PERFORMANCE panel (no change to preset).
K1 = POLY / MONO / CHORD / ARP
K2 = SINGLE / MAJOR / MINOR / 7 / MAJ7 / MIN7 / SUS2 / SUS4 / OCT / USER
K3 = 1/8 / 1/16 / 1/32 / 1/8 triplet / 1/16 triplet
K4 = Gate length 10–100%, 5% increments
PRESETS = UP / DOWN / UPDN / RANDOM arpeggiator directions
Hold two or more keys and press SEL in PERFORMANCE to capture USER shape.

ARP runs from its own 96 PPQN clock while transport is stopped; while the
transport runs it follows the common sequencer tempo. To print ARP notes,
select SYNTH -> SEQ, arm REC or OVR or WAIT, and hold chord roots. Printed
ARP events retain tick positioning separately from ordinary FM step notes.
The FM lane mute also mutes printed ARP playback. PRINT capacity 256 events.
The standalone printed lane participates in clearing, undo, half/double,
and per-cell clear; post-quantise intentionally leaves its recorded raw tick
positions intact, matching the desktop's separate arp tick lane model.

LIMITATIONS — NOT COMPLETE DESKTOP PARITY:
- Two simultaneous hardware FM voices only (desktop synthesizer has twelve).
- Chord mode prioritizes the lowest two notes in the desktop chord shape.
- Arp can play all in-range chord tones one at a time, but pitches outside the
  physical 27-key FM map are not yet accessible.
- 256 printed events maximum, one printed event per tick.
- No persistent save-to-device workflow in this update.
- No extra full voice synthesis algorithms or new FX in this update.

SOURCE SAFETY
-------------
This patch layers onto Beta48 FIX5 without touching it; it retains exact
stock V15 firmware CRC/geometry gates, boot region checks, resource ceilings,
all inherited sample/diagnostic/factory VCED checks, and the 8-character
FM-1_950 uploader identity. Legacy mono-routing validation is applied to a
disposable identity-adjusted copy ONLY, not the actual binary input.

Local tests compile and execute the performance fragment under native -Os;
full AC791N compilation, linked resource use, FWSC safety review and physical
hardware testing can only be completed on the user's Mac and FM-1.
