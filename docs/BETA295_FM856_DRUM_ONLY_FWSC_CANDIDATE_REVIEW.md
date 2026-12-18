# B295 — Review-only FM856 dual-core drum firmware candidate

**18 December 2026.** Prepared after owner B294 package-layout PASS. **Source staged, Mac candidate generation and independent owner evidence pending.** This is *not* an approved firmware installation.

## B294 actual owner evidence

Uploaded `B294_FM854_FWSC_WRAPPER_NATIVE_DRYRUN_REVIEW_ONLY.zip`, SHA-256 `c5022d83a20beb7ee03c886c3bdee3464af7d11e1d0897faab5444df706bbf3c`. ZIP CRC passes; receipt `guards_pass:true`.

Actual decoded FM854 original wrapper, exact rollback SHA-256 `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf`:
- AC791N UFW, 8 members, outer identity `FM-1_854`, 699,956-byte firmware package. All relevant header/list/member CRCs pass.
- Carried encrypted `flash.bin`: `0x00000..0x92FFF`; JLFS `app.bin` starts physically at `0x4120` and has 581,564 allocated bytes. Manufacturer VM descriptor starts at `0x93000`, length `0x56000`, and is not itself part of the carried `flash.bin` payload.
- B290 CPU0 six-FM/Bass + CPU1 16-drums integrated native image **185,148 B**, SHA `3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304`. Fits the JLFS app slot with 396,416 remaining bytes, with 166,820 B from its end to the protected `0x5A000` code/bank boundary.
- Native B290 differs from FM854 in **172,730 bytes** of the common 185,148-byte prefix. This is an **FM846-source recompile plus rebased overlays**, not a local binary hotfix to FM855 or FM854.
- The two application placeholders still say `FM-1_994` in B290. The candidate must use a fresh distinct identity, chosen here as **FM-1_856** for review.
- Historical ROM A/B/C offsets `0x45007`, `0x57C07`, `0x6A807` (relative to app.bin) were **not authenticated specifically for FM854**. Consequently no bank repack is assumed or permitted. Preserve every FM854 byte beyond the new program prefix, not merely these historical offsets.
- The experimental B-Boy journal `0xA0000..0xA3FFF` sits inside the manufacturer VM descriptor, `0x93000..0xE8FFF`. This is **not proof of corruption**, but ownership and updater erase/persistence cannot be asserted without device-side validation.
- The rollback file is available and hash matched on the Mac. The *currently installed FM855* project and sound-bank bytes were **not** read, and firmware-preservation of those on-device bytes is **not proved**.

## What B295 does now

B295 is the first **package-construction step**, deliberately still review-only:

1. Accepts only the exact hash-pinned B294 owner PASS ZIP, exact B290 native ZIP/image, and hash-pinned FM854 rollback FWSC. Independently parses FM854 UFW eight entries and its original decrypted JLFS allocation and CRCs.
2. Replaces precisely the first **185,148 bytes** of the FM854 `app.bin` area with B290 integrated native code. It changes only its *two* existing `FM-1_994` literals to `FM-1_856` (identical length); no other patch or feature modification is allowed.
3. Retains the **entire remainder of the FM854 app slot and all bytes from physical flash address `0x5A000` onwards**, as well as protected preflash, non-app JLFS metadata, configuration, ROM sounds, OTA/tail and seven non-flash UFW payloads *byte-identically*. The experiment cannot preserve an unknown *current-device* bank by cloning the old rollback bank: user backups remain essential.
4. Recomputes *only* the original app JLFS and app-area CRC/header fields, flash member CRC, UFW table and header CRCs, and outer `FM-1_856` identity markers.
5. Reparses the candidate and checks it using **two distinct SFC/JLFS decoders**: the StageAZ package codec and independent B294 decoder. Any original plaintext change outside the approved JLFS CRC bytes and B290 native prefix is STOP.
6. Produces the candidate `FM856_B295_DRUM_ONLY_REVIEW_ONLY_DO_NOT_FLASH.fwsc` **inside** an evidence ZIP together with an untouched FM854 rollback, receipt and an explicit no-flash warning. Neither script nor tests interact with USB or flash hardware.

**Important:** A B295 PASS validates an *offline firmware package* and exact byte preservation relative to FM854. It does **not** prove musical parity with the presently installed FM855, preservation of user project storage, actual physical 1 ms CPU1 worker deadlines, long-STOP/idle reset stability, natural B265 auto-launch after FLASH or any Companion FM856 version allowlist. The previously observed overloaded-project FMUS crackling remains to be benchmarked physically.

## Mac procedure

From existing B294 branch and a clean working tree (untracked `scripts/b276/` may be required; keep it):

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short
    git fetch origin
    git switch --track origin/feature/b295-fm856-drum-only-fwsc-candidate-review

    python3 -m py_compile scripts/beta295_fm856_drum_only_fwsc_candidate_review.py
    python3 -m unittest discover -s tests -p 'test_beta295*.py' -q
    python3 scripts/beta295_fm856_drum_only_fwsc_candidate_review.py --preflight-only
    python3 scripts/beta295_fm856_drum_only_fwsc_candidate_review.py

If branch already exists locally, switch to it and `git pull --ff-only origin feature/b295-fm856-drum-only-fwsc-candidate-review` instead. Use `&&` between verification steps when pasted as one command, so errors stop execution. Do not clean or delete untracked `scripts/b276/` artifacts.

A PASS writes `B295_FM856_DRUM_ONLY_FWSC_CANDIDATE_REVIEW_ONLY.zip` inside a new `hardware/ac791n/build/B295_FM856_REVIEW_*/` directory; STOP produces the same review ZIP with receipt and traceback, **no firmware file**. Upload this ZIP on either outcome.

## Gates before even considering a physical trial

- **Independent B296 package byte audit** of the exact B295 produced firmware with its SHA-256, UFW/JLFS CRC, OEM VM and protected bank geometry; verify complete outer firmware wrapper and inner identity.
- Update and verify **Companion's exact firmware identity allowlist** to recognise `FM-1_856` while retaining FM855 backup/restore; include tests for sound A/B/C, DX7 synth banks, all 16 drum pads, projects and protocol compatibility. Do not claim that a firmware identity change alone proves communication.
- Owner verifies full current project and all sound-bank backups from installed FM855 before considering any firmware trial; retain independent exact FM854 rollback.
- Reconfirm known-good FM855 project/playback baseline and matched busy project benchmark. New image's physical 1 ms worker / 5 ms render-time and stop/idle/save stability remain unknown.
- **Explicit owner approval of one exact candidate FWSC SHA-256**, only after reviewing audit and backup plan. The script returns `flash_approved:false` unconditionally.

The goal is to obtain a genuinely testable, independently audited candidate rather than prolong architecture-only reviews. No running device was altered by B295.

## B295 Companion 0.3.32 source update (staged, not physical verification)

B295 also updates the existing full Web Companion (not a separate application). It recognises exactly `FM-1_856` alongside `FM-1_855` for existing checksum inventory, bank/synth/drum restore protocol gates and saved sound-backup manifest parsing. The FM831-only gate-extension feature remains explicitly **not** supported for FM856, while the previously supported slice-mode format remains accepted. Unknown versions such as FM857 or trailing characters remain rejected. The interface displays a reminder to verify backups before playback and changes the version caption to **0.3.32**.

The original `scripts/start-bboy-companion-fm855.sh` accepts both web versions 0.3.31/0.3.32, preserving the installed FM855 workflow. A separate `scripts/start-bboy-companion-fm856.sh` serves the same complete Companion code with the new exact identity guard. The new `web/tests/fm856-candidate-readiness.test.mjs` checks the allowlist, sound/pad write gates, unsupported versions and release notes. **These are source/host checks only**: successful physical Web MIDI read/restore and B290 protocol compatibility still require actual hardware acceptance and a disposable backup.

On the B295 branch, run before package generation:

    node --test web/tests/fm856-candidate-readiness.test.mjs web/tests/fm855-owner-trial.test.mjs web/tests/protocol.test.mjs web/tests/gate-stretch.test.mjs

If they pass, launching the browser Companion for **current installed FM855** remains:

    bash scripts/start-bboy-companion-fm855.sh

Only after explicit owner-approved new firmware installation should the B295 branch's FM856 launcher and actual FM856 device identification be tested:

    bash scripts/start-bboy-companion-fm856.sh

The browser app does not flash firmware. The new identity allowlist does not imply the physical device has been tested, and it must not be used to send a restore to an unidentified or malfunctioning device.
