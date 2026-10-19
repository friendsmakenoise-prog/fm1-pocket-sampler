# FM-1 B-Boy Beta 8.4 — read-only legacy USB reply consolidation (review only)

Hardware-confirmed source baseline: FM-1_769; candidate: FM-1_770.

Three read-only diagnostic handlers now share just their 7-bit checksum/trailer calculation. Shared six-byte header generation increased code size in host tests and has been rejected. All request validation, read addresses, interrupt gates, fingerprint computation, USB fallback, and results remain unchanged. The 16 KB application reserve is not altered. No device writes, erases, DSP, display, sequencer, MIDI Project Sync, or sample-bank changes.

The native host harness compares all response bytes/side effects across 75 cases. It does not replace full JieLi compilation, memory verification, independent FWSC audit or on-device stress testing. Actual byte savings may be positive or negative depending on JieLi compiler.

Keep FM-1_769 installed. Build only with the supplied Mac guarded wrapper and upload Beta84_Reclaim_Review_Bundle.zip or resource diagnostic.
