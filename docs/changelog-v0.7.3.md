# v0.7.3 — Quick FX Return

- Outside SEQ, **FX** is now a temporary performance shortcut: `FX1 DELAY SEND → FX2 LOFI SEND → RETURN`.
- The exact origin is remembered: Sampler/Synth/Drum page, or the previous Mixer strip.
- The temporary visit does not use the normal instrument-switch path, so underlying synth/transport/audio state keeps running.
- On **SEQ**, FX remains **APPLY Q** exactly as before.
- The old generic Sampler/Synth FX placeholder route is retired from normal control flow.
- Explicit navigation away from the temporary send pages cancels the stored return target, preventing stale-page jumps.
- v0.7.2 assignable duck source, v0.7.1 mixer mutes/input safety and v0.7.0 Undo/HALF/DOUBLE are unchanged.
