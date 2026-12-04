# B201 / FM827 UI refinement review

Owner FM826 test: splash ~3 s, Home, navigation/LEDs, all six tracks and Companion identity/bank verification PASS. Logo movement visible but needs smoother motion; tone audible but more beep than ding. Not full transfer acceptance. Both FM826 host workflows passed (47215903671 / 47215903572).

B201: target 24 intervals at 33 ms, ease-out, physical dirty-strip union of old/new logo, chime only after landing frame drains. Original 3-part inharmonic bell (1046.5 / 2197.65 / 3150 Hz), independent decays and interpolated oscillator, ~550 ms, physical master volume. Start timer after audio/bank init. More saturated mint/coral/violet plus channel accent palette across normal renderers, contrasting slate background, 4x4 generic physical drum pads with mute and selected states, no misleading factory names. Home differentiated row accents. Existing control maps, sequencer geometry, DSP, LED scheduler and storage unchanged except boot chime; no framebuffer. Still a partial UI overhaul, piano rolls and sampler modes follow separately.

Use exact B197 and B199 native ZIPs retained on Mac. Source-only and native review require both; no FWSC. Review actual code, SRAM relocation, new CPU/audio timing and hardware UI before packaging. B199/B200 provenance and rollback unchanged. No claim of real 30 fps or final bell quality until hardware testing.
