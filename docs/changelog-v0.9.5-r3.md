# v0.9.5-r3 — Hardware Beta 3.2: Static LCD Audio Isolation

- Keeps the Beta 3.1 monophonic msfa/DX7 INIT VOICE render path unchanged.
- Disables all normal-mode LCD traffic after ALNK0 audio starts.
- Keeps boot/static status display before audio start.
- Keeps recovery/update displays, but those paths stop audio before drawing.
- Retains MASTER, keybed, FMUS instrumentation internally, and all recovery/package gates.
- Diagnostic goal: determine whether the hardware-observed note-release pop is caused by foreground LCD servicing starving ALNK0 audio.
