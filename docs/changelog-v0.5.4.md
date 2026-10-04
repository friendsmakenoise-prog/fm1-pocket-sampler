# v0.5.4 — Workflow Lock

Final polish build for the v0.5.x desktop groovebox workflow.

## Navigation

- **SEQ is now a toggle.** Entering SEQ remembers the last non-SEQ working page for the current instrument.
- Pressing SEQ again returns directly to that page: e.g. SYNTH ARP → SEQ → ARP, or SAMPLER EDIT → SEQ → EDIT.
- SAMPLER and SYNTH keep independent return pages, while HOME remains the deliberate top-level instrument chooser.

## ARP loop/overdub polish

- During active FM ARP print/overdub, a stored printed event on the exact same arp clock edge is no longer monitor-played underneath the held live arp.
- This prevents the accidental second-pass / loop-boundary doubling that could sound like a hanging note when the printed stream and live arp met.
- Releasing the held arp source immediately restores normal printed-event playback.
- Intentional note overlap created by FM NOTE EDIT gate values above 100% is unchanged.

## Scope lock

- No new engine or HOME features are added in this pass.
- v0.5.x is considered complete at v0.5.4. Mixer/Drum/session-expansion work moves to 0.6.x.

## Validation

- Portable core: 5/5 tests passing.
- Desktop source passes C++17 syntax validation against the Raylib 5.5 API surface used by the project.
- macOS simulator build/audio behaviour remains the authoritative runtime check.
