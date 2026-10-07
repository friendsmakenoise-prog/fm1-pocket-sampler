# v0.9.4 — Hardware Beta 2.2: Four-Voice Polyphony Proof

## Real-hardware baseline

Beta 2.1 (`FM-1_821`) passed on the real FM-1. The fixed six-operator voice plays cleanly across the keybed, the pitch-dependent note-off click is gone, last-note behaviour is stable, rapid retriggering produces no stuck notes, and `FMUS` held at roughly 366 us peak for one active six-op voice against an approximately 5805 us half-buffer deadline.

## Beta 2.2 target

Beta 2.2 changes one major variable only: polyphony. The physically-proven fixed patch, audio path, MASTER scaling, recovery path and LCD/audio guard remain in place while the temporary FM proof expands to four independent voices.

- package identity becomes `FM-1_822`;
- four independent 6-op voices are available simultaneously;
- each voice keeps the same two 3-op stacks and four-stage operator envelopes as Beta 2.1;
- allocation prefers a free voice, then an already-releasing voice, then deterministically steals the oldest active voice;
- independent physical note-on/note-off replaces the monophonic last-note allocator;
- the LCD remains completely quiet while any voice envelope is active, preserving the Beta 2.1 de-click fix;
- `VPEK` records the peak number of active voices in the completed phrase;
- `FMUS` is reset at a clean phrase start and records the peak render time for that phrase;
- the 256-frame half-buffer deadline remains about 5805 us.

## Hardware test plan

After the candidate passes package review, test separate clean phrases with one, two, three and four held notes. Wait for the release tail and LCD update between phrases, then record `VPEK` and `FMUS`. This produces a simple real-hardware scaling curve without allowing display DMA to interfere with active audio.

Then test a fifth held key while four voices are already sounding. The oldest voice should be stolen deterministically; no stuck note, click or audio deadline overrun is expected.

This remains a fixed-patch scaling proof. It is not yet the exact msfa/DX7-compatible engine and does not yet add DX7 algorithms, feedback, pitch EG/LFO, VCED/VMEM or Yamaha SysEx.
