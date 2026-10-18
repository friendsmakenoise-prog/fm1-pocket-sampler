# Next stage after Bass gate repair — shared COMP / SIDECHAIN design

This is a **design note**, not implemented DSP. Keep 763 as stable while restoring performance. The experimental 764 six-bus ducking was reported to glitch as sounds/effects accumulated, despite passing static memory checks. Do not merge that per-bus ducking source into the Bass repair.

## Routing goal

* A/B/C sample buses + FM + Bass feed **one combined music bus**.
* Drum bus bypasses the compressor in both modes (selected kick can trigger sidechain mode). Mix uncompressed drums with the compressed music output.
* Music bus COMP mode uses an HP-weighted (approximately 110 Hz) sidechain detector to avoid pumping purely from Bass fundamentals; full-band music output unchanged.
* SIDECHAIN mode derives the gain envelope from the selected mapped P01..P16 drum-pad trigger, rather than a full-band detector. This deliberately produces pumping. Only **one** compressor/ducking gain stage after the A/B/C/FM/BASS sum, not six inserts.
* COMP/SIDECHAIN share an envelope/gain multiplier; user modes are mutually exclusive. No auto makeup boost. Preserve original six-mixer channel LEVEL, FILTER, CRUSH, FX1, beat repeat behaviour. Existing per-channel DUCK/COMP UI is a placeholder pending UI simplification.
* Feedback limit only changes tail decay, **not** the 3072-byte delay/beat-repeat buffer allocation. Do not shorten/resize that ring until repeat duration (especially 1/4 at slow tempo) is revalidated.

## Engineering gates

1. Measure FMUS peak and glitches on 763 versus 764 with identical arrangement. FMUS timing is not whole scheduler/ISR latency.
2. Implement shared-music-bus separation by re-routing summation carefully; **preserve separate FX1 sends, delay return and beat-repeat path**. Dry uncompressed drum path should remain isolated. Avoid clipping ahead of compressor.
3. Add control-rate VCA envelope and detector; never divide 64-bit by variable divisor (AC791N linker lacks __divdi3).
4. Test unity bypass bit-exactness, full-band bass pass-through, kick trigger order vs pad mapping, compressor release, level match/no makeup, stop/restart/repeat interaction, 6-track stress test.
5. Hard resource gates unchanged: min 16,384 bytes application reserve, max 98,304 RAM data/bss, 24,576 fast RAM code. **Prefer additional app margin**, and measure stack high-water/render timing.
6. Stage a separate firmware version and Companion allowlist revision only after full JieLi build and independent binary audit.

No code for shared compressor has been added to Beta 7.9B / FM-1_765.
