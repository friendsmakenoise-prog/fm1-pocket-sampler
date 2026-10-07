# v0.9.5 — Hardware Beta 3: First Real msfa/DX7 Voice

## Real-hardware baseline

Beta 2.2 (`FM-1_822`) passed on the physical FM-1 with four simultaneous
six-operator proof voices. Measured half-buffer render peaks were approximately
507 us / 750 us / 992 us / 1225 us for one through four voices, with clean
voice stealing and clean transition into USB recovery.

## Beta 3 target

Beta 3 deliberately drops back to one voice and replaces the temporary B-Boy
FM renderer with a compact C port of the low-level Google msfa/Dexed DX7 path.
The goal is correctness and real-hardware timing before scaling the real engine.

- package identity becomes `FM-1_830`;
- audio still uses the hardware-proven 44.1 kHz ALNK0 path;
- synthesis runs in msfa's native 64-sample blocks, four blocks per 256-frame
  hardware half-buffer;
- the exact msfa 32-algorithm routing table is present;
- msfa-style operator, feedback, envelope, sine, exp2 and frequency lookup paths
  are present;
- the frozen diagnostic voice is Dexed's 155-byte `INIT VOICE` VCED payload,
  algorithm 1, feedback 0;
- standard 27-key F3..G5 note mapping and last-note priority remain available;
- `FMUS` remains the peak render time for a 256-frame hardware half;
- the Beta 2.1 LCD/audio guard and all application-level M-UPGRADE recovery paths
  remain unchanged.

`INIT VOICE` has zero LFO amplitude/pitch depth and neutral pitch-EG levels, so
LFO and pitch-EG are intentionally outside this first core bring-up without
changing the frozen patch's expected behavior. Arbitrary VCED/VMEM patches,
exact nonzero fine/detune behavior, controllers, Yamaha SysEx and polyphony are
later Beta 3.x milestones.

## First hardware test after package review

Play one middle note at a conservative MASTER level. The expected sound is the
plain DX7/Dexed INIT VOICE rather than the richer temporary Beta 2 proof patch.
Record `FMUS`, verify note-off is clean, then verify pitch mapping and recovery.
The important result is that the real msfa/DX7 path runs correctly and inside
the ~5805 us half-buffer deadline.
