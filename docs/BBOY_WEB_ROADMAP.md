# B-Boy Web active roadmap — FM824

Web is the main Companion; desktop recovery tools retained. Hardware evidence: Sample A restored CRC B6F990C5 in 9.68s, user reports C 8.49s; packed backup previously measured 3.98s on FM823. Occupied replacement and reboot playback confirmation outstanding.

## Transfer completion
- [x] Archive/library inspection, inventory, individual packed backup, initial A/B/C upload trial.
- [x] Web 0.2.5 shared four-bank restore engine, BK11+BBS1 validator matching existing Python bank inspection. CI/hardware acceptance pending.
- [ ] Packed drum upload: preserve physical encrypted region/sector authorisation and BBD1/kit validation; firmware work, no legacy fallback.
- [ ] Song save and RAM recall, exact BBP1/FX validation and backup.
- [ ] Unified project restore with per-component comparison, one physical authorisation and verified backups; batch lease integration.
- [ ] Playback/reboot and recovery validation.

## Sample editing — explicit deliverable
- [ ] Audio import WAV/MP3/FLAC/OGG as browser decoders support; source rate/duration and hardware capacity.
- [ ] Waveform overview, zoom/pan, transparent selection, left/right click start/end, audition selected range.
- [ ] Non-destructive trim, gain/normalise, fades, mono conversion, optional zero-crossing snap.
- [ ] Assign A/B/C, resample to 14.4 kHz mono 76,800-byte u-law bank; explicit pad/crop preview, no silent truncation.
- [ ] Original and prepared sample plus metadata saved in central Samples library; audition encoded sound and use shared packed engine.
- [ ] Manual/equal chops, per-slice playback reverse (not destructive reversal), loop/tune/level, compatible slice metadata.
- [ ] Future resampling/time stretch and flexible storage subject to real hardware CPU/space audit.

## Creative workflow
- [ ] Drum kit editor; DX7/Bass patch librarian/import/preview.
- [ ] Extended groovebox/editor, sequencers, mixer/FX and library refinements.
- [ ] Firmware: cross-bar overlaps, reverse slice playback, UI/LED refinements and CPU profiling.
- [ ] Multiple save slots and storage allocation review.
- [ ] Windows/macOS/Linux Chrome/Edge tests; licensing review before public hosting.
