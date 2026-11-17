# B168 — B-Boy one-gesture Restore Profile: protocol contract, NOT live

17 November 2026. Owner has FM821 and FULL Companion 1.3.11 working, but restoring saved sounds is extremely stop/start: currently HOME+SELECT is needed separately for each changed A/B/C sample, DX7/Bass bank and 16-pad drum. Owner's desired UX is **one click Restore Profile plus one physical authorisation**. First solve interruption/gestures, then measure why 76800-byte files take so long.

## Confirmed cause from repository

FULL Companion Restore Profile executes one physical sender for each changed A/B/C slot, followed by one DX7+Bass sender and a one-pad drum sender per changed drum. Each sender triggers a separate callback to BankTransferTab._confirm_at_device: a modal asking to hold HOME+SELECT. This is deliberate, not just GUI redundancy. The actual FM821 firmware checks physical HOME+SELECT on the HOME page and stopped/idle engine for every destructive BEGIN. In hardware/ac791n/project/beta126_drum_firmware.c, b126_usb_service reads both physical buttons and passes the boolean to b126_receive; beta126_drum_wire_core.h rejects BEGIN when physical_confirmation is false. Original A/B/C and DX7 protected senders follow analogous BEGIN contracts. Each sender also opens its own MIDI session, double-reads existing data and performs local backup, CRC verify and physical post-write readback.

**Removing the dialog alone cannot make the device authorise future writes.** Requiring the owner to hold two keys continuously through many minutes of transfers is also not an acceptable final UX. Never fake firmware capability or simulate HOME+SELECT from Mac software.

## Proposal: one physical gesture for a bounded exact restore job

Before any write, the Companion verifies the selected immutable backup snapshot, takes an independent physical Before Restore snapshot, calculates exactly which items differ and freezes the ordered plan. The user clicks Restore Profile once and approves the plan. The FM-1 at HOME, with transport fully stopped, consumes one fresh HOME+SELECT gesture to ARM precisely this one job. An optional status page could display RESTORE ARMED: X BANKS and allow hardware CANCEL.

The new protocol must be explicitly implemented and advertised by independently linked *future* firmware (not FM821). It binds a device identity, firmware revision, unique session token, exact source profile/Before Restore hash, every target/service/BEGIN CRC, verified intended final bank digest, original NOR geometry and expected number/order of destructive operations. A new BEGIN must match the next authorised entry, consume at most one item, and accept no unrelated write. Existing independent CRC, SELECT, DATA, SEAL, VERIFY, COMMIT, source readback and physical full post-write readback remain mandatory. Authorisation expires after a bounded wall-clock lifetime, short inactivity and on disconnect, reboot, abort, unsafe transport/page, bad nonce, CRC mismatch or failed post-write check. No automatic retry after partial NOR write. If anything fails, STOP with exact completed components and the unchanged Before Restore backup.

Do not store this as permanent setting, do not relax the original 56-sector whitelist, and do not let the Companion authorise itself. A host-side flag saying 'device supports one-gesture' is not proof of a real firmware receiver; FM821 continues to require independent HOME+SELECT on **every** old protected BEGIN.

## Work completed

- New companion/bboy_beta168_restore_session_contract.py: pure deterministic data model and review lease state machine. No USB/MIDI imports, no physical flash actions. Its device_requires_per_begin_confirmation() deliberately ALWAYS returns True for current FM821, even for fabricated capability dictionaries; it cannot be used to waive hardware checks.
- New tests/beta124/test_beta168_restore_session_contract.py: 16 tests covering one authorisation across three ordered bank transactions, future capability absence, frozen manifest hash, physical gate, token/nonce, before/after bank hashes, per-bank commit/readback, timeout, disconnect, unsafe transport, wrong device/version and no hardware I/O.

**This is a software specification and offline model, NOT a functioning firmware service, device UI or new full Companion app.** No change to installed FM821/Companion 1.3.11, no FWSC, no live USB operation.

## Next implementation milestones

1. Audit exact current FM821 USB03/USB04/USB05 C receiver ownership, timing and RAM/code budget. The B164 linked build leaves 10800 B RAM and 6064 B before 16-pad BBD1; minimum reserves 3072 and 4096 B. New manifest/lease C structure MUST fit and preserve safe system/Timer5/ALNK/LED ownership.
2. Build separate additive C 0x06 authorisation protocol, reject legacy firmware, require real device HOME+SELECT once, and bind host plan CRC/targets through each existing service's protected BEGIN. No permit from host flag alone. Add native C harness and fail-closed fuzz/negative tests; verify USB source and transport binding.
3. New complete Companion 1.3.12 UI version with true single-button 'Restore Profile' experience, continuous progress and separate receipt per component. Keep 1.3.11 and per-BEGIN path as rollback. Don't show one-gesture option unless real FM-1 advertises and proves new firmware capability.
4. Genuine Mac JieLi source/link/ELF and full FWSC read-only checks plus specific later owner approval for device trial. Verify 16 drums/ABC/DX7/Bass/projects, restore after interruption, original data protection and before/after CRC. Only then look for transfer latency bottlenecks; never remove readback to improve apparent speed.

## Offline tests

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git fetch origin
    git switch --track origin/feature/fm821-b168-one-gesture-restore-contract-review
    python3 -m unittest discover -s tests/beta124 -p 'test_beta168_restore_session_contract.py' -q

GitHub PR and host CI are review only. Do not use current model to make any physical NOR write.
