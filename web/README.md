# B-Boy Companion Web — local Web 0.3.36 (FM858 review compatibility)

### Web 0.3.36 — exact FM858 identity and verified backup/restore paths (B318)

Adds only the **exact FM-1_858** identity to the existing Companion 0.3.35 protocol and archive allowlists: full double-read complete-project capture; all three A/B/C sample banks; DX7/Bass; drum physical backup and restore; and slice modes. All original FM855/FM856/FM857 transfers stay available. FM859, malformed suffixes and FM831-only sampler gate extensions **remain blocked**. Web MIDI packet grammar, transaction timing, sample format, CRC requirements, consent-before-restore, explicit before/after identity checks and protected NOR handling are unchanged. No firmware updater exists in Companion.

The **FM858 diagnostic firmware is not yet installed or approved**. This is *source and fixture acceptance only*, not evidence from live FM858 hardware. Current FM857 saved project and sound backups, distinct FM857 recovery firmware, physical NOR readback where possible, and an explicit immutable FM858 firmware SHA approval are still prerequisites. The existing port **8765** is retained; installing/updating the currently running Companion is not automatic. The review launcher is `scripts/start-bboy-companion-fm858.sh` and checks the version and exact allowlist before serving local files.

---

# B-Boy Companion Web — local Web 0.3.35 (FM857 owner workflow)

### Web 0.3.35 — FM857 occupied-bank backup and five-minute source preview

The installed FM857 firmware identity was already accepted in the guarded
packed-restore protocol in Web 0.3.34. However, a separate **local backup
writer** in `web/library.mjs` still rejected anything after FM846. Therefore,
a restore of an *occupied* Sample C would fail while saving the mandatory
pre-write backup, often presenting like a firmware mismatch. Web 0.3.35
changes the library writer to use the same **exact** supported-identity and
drum-write predicates as `web/protocol.mjs`; it also repairs FM857 drum kit
backup/edit paths. Unknown FM858 and excluded firmware identities remain
locked, and all existing backup, nonce, CRC, physical confirmation, no-retry
and write-result checks remain unchanged. No firmware changes are required.

Both source-audio editors now accept **up to five minutes (300 seconds) of
source audio**, subject to a 128 MiB source-file and 30-million decoded-frame
guard. Cached waveform peak blocks keep zoom and pan workable on long files.
This applies to desktop **preview and source selection only**, not device
capacity: each A/B/C sample remains **76,800 bytes at 14.4 kHz, 5.333 seconds**;
drum pads retain their individual limits. Source audio is processed locally
and may be stored in the selected B-Boy Library alongside the prepared sample.

To replace Sample C safely: select B-Boy Library, connect/identify **FM-1_857**,
import a song in Samples, select an excerpt of no more than 5.333 seconds,
choose Sample C, save the prepared sample, then use its selected Library entry
to restore Sample C while the unit is STOPPED. Verify the original bank was
backed up, approve the explicit device-side physical confirmation and check
the final CRC. If a prior attempt stopped **after BEGIN**, do not retry until
the device/bank's recovery status is inspected. No automatic transfer occurs.

Test: `sh scripts/run-bboy-web-tests.sh` plus
`python3 scripts/serve-bboy-companion.py --check`. No user-device write
or hardware audition has been claimed from source test results.

Historical baseline: FM823 and Companion 1.3.22 B194, owner reports a successful sample restore in less than a minute on 29 Nov 2026. Baseline commit 8b93c0acbb1ba189ecc968175fe50e6fb4771c1e remains unchanged on the existing branch.

Local browser preview (no firmware deployment): from repo root, stop any
older Companion server on port 8765, then run:

```sh
sh scripts/start-bboy-companion-fm857.sh
```

This uses a loopback-only no-cache server, prevents stale Companion code when
switching Git branches, and refuses to steal an occupied port. The footer must
read **B-BOY / WEB 0.3.35**. Open `http://localhost:8765/` in Chrome or Edge.
Open http://localhost:8765 in Chrome or Edge desktop. Close the Python Companion. Connect with explicit MIDI permission and matching input/output, then check sound-bank checksums. Explicitly gated packed-bank, song, and drum write requests are now implemented for the exact supported firmware identities, with automatic backups, confirmation and CRC/readback verification. Event-driven, one outstanding request, no automatic retry. Actual Web MIDI delivery and compatibility on Windows/Linux still require verification.

Library migration: `python3 scripts/bboy_library_migrate.py` scans the known backup roots if present. Repeat `--source PATH` for other roots. Add `--copy` to create a new ~/Documents/B-Boy Library. All regular files and original directory structure are preserved under Legacy Imports; convenience copies of unique complete/song project archives, kits and firmware are listed in their respective folders. Content hashes checked on copy, not a semantic verification of every legacy archive. No old folder deletion, no symlink following, no overwrites. Index records duplicates and original source paths. User should inspect skipped entries and verify key archives before deleting anything. Never commit the private library or index.

The Web app now has verified project/profile readers, selective guarded restoration, sample editor, synth-bank and drum tools, complete-project capture, and local library support. Outstanding items: physical FM855 restoration/timing proof, filter persistence and the post-export PLAY reset. Keep Python recovery available until hardware parity is demonstrated. Browser local files never uploaded; no analytics or external scripts. No public deploy until licensing, private assets, and recovery procedures are reviewed. GitHub Pages may require separate public sanitized repository or appropriate plan/access settings; do not change repository visibility.


### Web 0.3.19
Web Companion 0.3.19 adds explicit FM840, FM841 and FM842 identities for existing packed bank/drum restore and capture/archive paths. FM839 guard-stop and unknown identities remain locked, FM831 gate extensions remain FM831-only. Exact B229/B231/B233 main source matched B217 byte-for-byte and compiled MSFA objects match; isolated core1 diagnostic ends before normal main startup, so unchanged storage/USB/project protocol supports host compatibility. Existing nonce, backup, CRC, confirmation, idle and readback requirements unchanged. Host CI pending; no physical transfer test on these identities or firmware flash approval. No native desktop redesign/update.


### Web 0.3.20
Web 0.3.20 adds exact FM843 compatibility for existing capture, archive, packed bank and drum restore paths. FM839 and unknown FM844 remain locked; recorded gates remain FM831-only. Original FM835 main and protocol unchanged. Existing backup, identity, nonce, checksum, confirmation and readback safeguards retained. Regression tests extended; CI pending for this commit. Physical transfers on FM843 not tested.


### Web 0.3.21
Web 0.3.21 explicitly adds FM844 for existing capture, archive, packed sample/bank/drum restores. FM839 and unknown FM845 remain locked; FM831-only gate extension remains restricted. Mixer layout remains 78 bytes; resonance is session-only and reset on project recall, so no new stored parameter or Companion FX editor. Existing transfer/backup/CRC/identity safeguards unchanged. New regression tests staged, CI and physical verification pending.


### Web 0.3.22
Web 0.3.22 adds exact FM845 identity for existing archive, capture, sample/bank/drum restore paths. FM839 and unknown FM846 remain locked, FM831-only gate extension remains restricted. Unchanged 78-byte mixer record; DJ filter preview session-only and resets to legacy on project recall. No new FX editor or schema. Existing transfer safeguards retained. CI pending, physical transfer unverified.

### Web 0.3.24
Explicit FM849 support for existing project/song, sample/synth bank, drum, capture and archive paths. FM847/848 and unknown identities stay locked; FM831 gate extension remains restricted. FM849 experimental: boot single-core for any transfer or onboard SAVE. Storage safeguards may retire CPU1; after preparing the benchmark, power-cycle, opt in, and check C1 ON and increasing ACK before measuring. Onboard LOAD may also retire CPU1; if it does, report the blocker rather than bypassing retirement. No wire protocol, record layout, nonce, backup, CRC, confirmation or readback changes. Physical FM849 transfers and benchmark recall with CPU1 active are not validated. Host CI pending.

### Web 0.3.25
Adds exact FM850 compatibility for existing archive/capture, song and packed bank/drum transfers. FM847/848/851 and unknown identities remain locked. FM831 gate extension remains restricted. Restore project and sounds while CPU1 is held, before deferred activation; do not transfer or save during the initial active benchmark. No wire protocol or schema changes. Host CI and physical FM850 transfer verification pending.

### Web 0.3.26
Adds exact FM851 compatibility for existing archive/capture, song and packed bank/drum transfers. FM847/848/852 and unknown identities remain locked. FM831 gate extension remains restricted. For the initial automatic-core trial, restore the project and sounds before playing notes or starting playback; stop playback before transfers. No wire protocol or schema changes. Host CI and physical FM851 transfer verification pending.

### Web 0.3.27
Adds exact FM852 compatibility for existing archive/capture, song and packed bank/drum transfers. FM847/848/853 and unknown identities remain locked. FM831 gate extension remains restricted. Restore the project before playing notes or starting playback for the initial FX trial; stop playback before transfers. No wire protocol or schema changes. Host CI and physical FM852 transfer verification pending.

### Web 0.3.28
Adds exact FM853 compatibility for existing archive/capture, song and packed bank/drum transfers. FM847/848/854 and unknown identities remain locked. FM831 gate extension remains restricted. Restore the project before playing notes or starting playback for the diagnostic trial; stop playback before transfers. No wire protocol or schema changes. Host CI and physical FM853 transfer verification pending.

### Web 0.3.29
Adds exact FM854 compatibility for existing archive/capture, song and packed bank/drum transfers. FM847/848/855 and unknown identities remain locked. FM831 gate extension remains restricted. Restore the project before playing notes or starting playback for the filter fast-path trial; stop playback before transfers. No wire protocol or schema changes. Host CI and physical FM854 transfer verification pending.

### Web 0.3.30 — experimental FM855 identity compatibility

Adds exact FM855 to established packed bank/drum/pad, song, complete-project and archive capture/restore allowlists. FM847/848, FM856 and unknown suffixes remain locked; the FM831 gate-stretch exception is unchanged. No USB wire protocol or archive schema changes. B278 R3 emulator checks PASS 4-drum and 16-drum serial/CPU1-parallel audio and state equivalence, but not sustained real-time hardware performance. The B277 FM855 firmware remains **REVIEW ONLY — DO NOT FLASH** pending explicit owner approval. Post-export PLAY reset and filter-character persistence issues are still open; host test and physical FM855 transfer results must be recorded separately.

### Web 0.3.31 — FM855 owner-approved hardware trial companion (B281)

Owner approved a controlled physical trial of the exact B277 FM855 candidate (SHA-256 `1967d6ceeeb04f4a0b861ee5404e76d9ff70291d60ff0d330a875422ebba800e`) on 17 Dec 2026. No firmware rebuild or change to USB protocol, identity allowlists, archive schema, sample/drum write engine, backup, CRC, confirmations or readbacks. B280 offline gates passed and exact FM854 rollback is SHA-256 `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf`. FM855 *physical* restoration and performance remain untested. Web UI now visibly labels the FM855 restoration-before-playback sequence. On-device firmware updating is NOT part of Web Companion.

For the FM855 trial, use `bash scripts/start-bboy-companion-fm855.sh` from the feature branch and open `http://localhost:8765/` in desktop Chrome or Edge. Choose your B-Boy Library, connect/identify FM855, select the complete project, verify bank CRCs and choose **Restore changed project sounds** only when needed. Preserve the original archive elsewhere. Each write requires explicit acknowledgement and may be boot-critical. If drum recovery is demanded, **do not power off or disconnect**. After successful restores reboot, reconnect, verify, then recall the song into RAM and use onboard SAVE to persist. Never test transfers while CPU1 audio playback is active. See `docs/BETA281_FM855_OWNER_TRIAL_COMPANION.md`.
