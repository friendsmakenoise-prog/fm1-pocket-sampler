# B-Boy Web Companion roadmap

[Current checkpoint](CURRENT_STATUS.md): Web 0.3.22 adds exact FM845 identity for existing archive, capture, sample/bank/drum restore paths. FM839 and unknown FM846 remain locked, FM831-only gate extension remains restricted. Unchanged 78-byte mixer record; DJ filter preview session-only and resets to legacy on project recall. No new FX editor or schema. Existing transfer safeguards retained. CI pending, physical transfer unverified.

Web is the main Companion; desktop recovery tools retained. Hardware evidence: Sample A restored CRC B6F990C5 in 9.68s, user reports C 8.49s; packed backup previously measured 3.98s on FM823. Occupied replacement and reboot playback confirmation outstanding.

Firmware creative/UI work is tracked separately in [Firmware creative/UI roadmap](BBOY_FIRMWARE_UI_ROADMAP.md). The detailed roadmap supersedes the short firmware bullets below for prioritisation, not hardware acceptance.

## Transfer completion
- [x] Archive/library inspection, inventory, individual packed backup, initial A/B/C upload trial.
- [x] Web 0.2.5 shared four-bank restore engine, BK11+BBS1 validator matching existing Python bank inspection. CI/hardware acceptance pending.
- [x] Packed drum upload: verified physical forward and reverse Pad 02 writes (35.60s and 32.64s), test tone and original snare audible; full readback/boot CRC passed. Post-reboot playback not explicitly confirmed.
- [x] Web 0.3.0 song-only save and RAM recall, prior snapshot backup, exact readback. Host/physical acceptance pending.
- [x] Web 0.3.0 guided changed-sound queue, per-bank/pad confirmation, verified backups, reboot then song recall. Host/physical acceptance pending.
- [ ] Single physical confirmation batch lease; firmware integration.
- [x] Complete V2 project save: actual two sound reads, song before/after, final CRCs, editable BBDK and original manifest format. Physical acceptance pending.
- [ ] Playback/reboot and recovery validation.

## Sample editing — explicit deliverable
- [x] Web 0.3.0 local audio import via browser decoder; decoded rate/duration and hardware limit.
- [x] Waveform overview, zoom/pan, transparent selection, left/right click start/end, audition selected range.
- [x] Non-destructive trim, gain/normalise, fades, mono conversion.
- [x] Web 0.3.4 review: local audio drag-and-drop into both waveform editors, using existing file import and transfer lock; browser acceptance pending.
- [ ] Browser recording: explicit tab/system capture where available, audio interface or virtual loopback input; local PCM capture, input meter, record/stop, permission and track cleanup, bounded duration, send to either editor; no automatic deployment.
- [ ] Optional zero-crossing snap.
- [x] Assign A/B/C, resample to 14.4 kHz mono 76,800-byte u-law bank; explicit pad/crop preview, no silent truncation.
- [x] Original and prepared sample plus metadata saved in central Samples library; audition encoded sound and use shared packed engine.
- [ ] Manual/equal chops, per-slice playback reverse (not destructive reversal), loop/tune/level, compatible slice metadata.
- [x] Web 0.3.10 offline tempo stretch (host-side, not on-device); 0.3.12 newest-first project ordering.
- [ ] Future resampling/on-device time stretch and flexible storage subject to real hardware CPU/space audit.

## Creative workflow
- [x] 0.3.3 review: select physical pad, import/trim/audition one-shot at its actual native rate/capacity, save original physical backup and local edited kit, send via existing guarded path. Hardware and visual acceptance pending.
- [ ] Drum kit editor: offline multi-pad editing, kit audition and management.
- [x] Synth bank editing: load, list 50 mapped DX7 + 10 Bass voices, rename, duplicate, import validated Yamaha .syx and replace selected slot, save working bank in central library. Host/physical acceptance pending.
- [ ] Synth audition and full parameter editing; not a requirement for bank librarian functionality.
- [ ] Extended groovebox/editor, sequencers, mixer/FX and library refinements.
- [ ] Firmware: cross-bar overlaps, reverse slice playback, UI/LED refinements and CPU profiling.
- [ ] Firmware Synth piano roll: pitch/time grid, note placement, selection, velocity and gate/duration editing; preserve polyphony, transport and sequence semantics.
- [ ] Firmware Bass piano roll: same navigation and note editing as Synth, preserving monophonic behaviour.
- [ ] Firmware Sampler gate mode: key-held slice playback with clean release, selectable alongside existing playback modes; record and replay note duration where supported, preserve one-shot and loop behaviour. Audit existing gated playback before changing it.
- [x] Companion 0.3.2 review: Simple default and Advanced detail tier, compact navigation, retain existing workflows and safety controls; Owner reports complete project load and song recall on 0.3.2; other transports not retested in this pass.
- [ ] Multiple save slots and storage allocation review.
- [ ] Windows/macOS/Linux Chrome/Edge tests; licensing review before public hosting.


Web 0.3.19 CI passed at b5f22a6: https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/49019233620 (web), https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/49019233564 (firmware). Physical tests pending. Include exact Companion identity compatibility in future firmware package checklist.


Web 0.3.20 exact FM843 compatibility passed both host CI workflows at 3f3d376: https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/49029234968 (web), https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/49029234904 (firmware). Physical transfer verification outstanding.


FX redesign: [specification](BBOY_FX_ENGINE_REDESIGN.md). Add versioned FX parameter editing and validated project round-trip alongside native changes; retain exact 0.3.20 identities and existing transfer safeguards. No Companion code change for design-only pass.


B237 filter preview is deliberately session-only, no new project fields. FM844 exact identity remains locked until native/package review; add identity and test with reviewed package. Versioned FX editing still pending.


- [ ] Expose existing recorded FM/Bass ARP tick events in Companion sequencer editing and verify complete archive round-trip: [ARP piano roll follow-up](ARP_PIANO_ROLL_EDITING.md). No schema change assumed before codec review.
