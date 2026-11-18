# Beta170 — Real device-side one-gesture restore receiver (review-only)

## User goal and current installed baseline

The owner wants to press Restore Profile and **hold HOME+SELECT just once**, instead of physically confirming every A/B/C, DX7/Bass and individual drum transaction. Restore transfers also feel extremely slow, with repeated stops. Physical **FM-1_821 and Companion 1.3.11 are working** and must not be overwritten. FM821's all-delay-off busy project reached 5,899 us; restoring repeatedly for diagnostic firmware would be an unacceptable shortcut. See issue #34 and the B168 model PR #36.

## Confirmed cause

Full Companion 1.3.11 Restore Profile currently invokes an independent sender for each changed A/B/C slot, one DX7/Bass bank, and every changed drum pad. Every sender calls the physical HOME+SELECT confirmation. This is enforced by the instrument: old firmware 0x03, 0x04 and 0x05 BEGIN requires the physical gesture on HOME with no active notes/playback. Simply hiding the Mac dialogs would fail the device permission gate and compromise safety.

## B170 device-side firmware implementation (NOT a firmware image)

Dedicated new branch `feature/fm821-b170-restore-lease-native-review` from B168, preserving the original full FM821/B164 source SHA `37c9b63aae15b249e9391582832760f2f62f9938c4ff0fa6a70ec3a615c37b12`. The generated native source changes exactly 3 original include directives and one USB service dispatch expression. All musical functions, FM synthesis, drum voices, FX, Timer5, LED, battery/USB, LCD, project/save/persistence and baseline source compile units are unchanged.

Files added:

- `hardware/ac791n/project/beta170_restore_lease_core.h` — HAL-free fail-closed C lease state machine. Up to 20 distinct ordered items (A/B/C, one DX7/Bass, 16 physical drums). Per-target original service/opcode, verified BEGIN CRC, expected final bank CRC, manifest CRC32, session nonce, source progress, 60-minute absolute timeout and 120-second inactivity timeout. Requires one *real hardware* HOME+SELECT gesture at ARM on idle HOME; no host claim can replace it. Subsequent BEGIN only if exact next manifest entry; never accepts unplanned B100 replace-anyway, unsafe interrupted writes or duplicate targets. Next item cannot be authorised until original firmware commit/sector CRC and device readback verification. Restore lease revokes on wrong CRC/order, failed ACK/verify, abort, unsafe page/transport or timeout. No code path performs NOR writes itself.
- `hardware/ac791n/project/beta170_restore_auth_service.c` — separate USB 0x06 namespace (CAPS/START/ITEM/ARM/NEXT/ABORT/STATUS). 7-bit SysEx body, length-bound nibble payload, valid checksum and response; ARM reads physical buttons from FM1 input HAL at the device, not supplied flags.
- `hardware/ac791n/project/beta170_abc_restore_service.c` — copies original 0x03 protected sender. Original B100/B101 device ownership, full before-bank/readback and original `bg_receive` remain. Only a matching already physically armed lease may replace *subsequent* per-BEGIN chord. Must COMMIT and then physically read back (`READ_END`) before next.
- `hardware/ac791n/project/beta170_dx7_restore_service.c` — copies original BK11K 0x04 service. Physical bank ownership, actual prior-bank backup-proven and Mac explicit replace gates retained, plus begin/VERIFY/READ_END tracking.
- `hardware/ac791n/project/beta170_drum_restore_service.c` — copies existing USB05 NOR/BN25+BBD1 app-tail C. Original 16-pad sector whitelist, full before-bank CRC, per-sector read/erase/program/seal and `b126_final_bank` JLFS CRC/remount mandatory. The lease can substitute only the repeated physical chord for its exact next planned pad.
- `scripts/beta170_fm821_restore_lease_native_review.py` — exact pinned B164 C regenerator, four minimal include/dispatch edits with byte-exact reversal guard, original HAL validation, independent source-only and real Mac JieLi native link with ELF section budget checks. Source-only and linked ZIP; **never packages FWSC**.
- `tests/beta124/test_beta170_restore_lease_native_review.py` — unit tests including a **compiled native C state machine harness** with one physical gesture across A, DX7, drum and fail-closed fuzz cases, source exact reversal, old HAL code path immutability and no device I/O.

## Safety and honest limitations

**This is an actual C prototype of future firmware behaviour, not a working Companion change.** Current FM821 still requires HOME+SELECT per sender; current full Companion 1.3.11 must not be tricked into claiming this protocol exists. No live USB/MIDI/NOR writes, no firmware image or device install was made.

The on-device manifest currently uses a CRC32 over 12-byte service entries: service (0x03/0x04/0x05), target, existing physical BEGIN opcode, reserved byte zero, BEGIN CRC32 and expected post-write CRC32. The *host* B168 abstract model also described SHA-256 snapshots and hardware unique identity; that is **not yet implemented on the device**. A future Companion must independently verify before/after banks, bind the exact connected unit/firmware and parse real device replies; a CRC32/14-bit nonce is not a cryptographic authentication token. Physical device chord, hardware NOR/bank restrictions, and completed readback are the actual protections here. This is not yet approved or production safe.

**Power interruption remains dangerous:** all three services use one-copy NOR, and drum app-tail erase can invalidate the bootable app until completely verified. Legacy readonly/physical ownership gates are not changed to permit new disk sectors; no persistence write mode or flash allocation was added. Careful independent C/native ELF inspection and owner-specific hardware trial permission remain necessary.

**High risk of flash headroom:** B164's linked app has 6,064 bytes to the BBD1 bank; design reserve is 4,096B, leaving only **1,968B** budget for the new service/adapters. If the real Mac link produces less than 4KiB bank separation or static RAM under 3KiB, the script **STOPS** even if raw native linkage passes. Do not shrink the protected drum bank, change code placement or lower safety reserves automatically. Any space recovery would require separate source audit.

## Exact Mac source/native review (no hardware operations)

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short --branch
    git fetch origin
    git switch --track origin/feature/fm821-b170-restore-lease-native-review

    python3 -m unittest discover -s tests/beta124 \
      -p 'test_beta170_restore_lease_native_review.py' -q && \
    python3 scripts/beta170_fm821_restore_lease_native_review.py --source-only && \
    python3 scripts/beta170_fm821_restore_lease_native_review.py --link-review

Never `git clean` or `git reset` ignored original firmware/native builds or restored project files. If branch already exists locally, use switch/pull --ff-only. The SHA-addressed build under `hardware/ac791n/build/beta170_fm821_restore_native_review/source-*/` should contain a `Beta170_FM821_One_Gesture_Restore_Native_Link_Review_Bundle.zip` **only if real Mac native link and all flash/RAM guards pass**. Upload that ZIP for independent review. If STOP reports margin, upload the STOP text and `StageBK9_FM808_REVIEW_ONLY.elf` for targeted code-size profiling—do not bypass the STOP.

## Following stages — not yet implemented

1. Add source/ABI-locked Companion 1.3.12 *full* restore scheduler for these exact `0x06` packets, one click, one physical gesture, actual session/CRC binding, verified `NEXT` per component, explicit receiver capability detection. Preserve full 1.3.11 app, all offline FM816–821 archives, backup receipts and original preflight. Legacy per-BEGIN flow remains the default on FM821 and any unsupported firmware.
2. Real Mac source/link/ELF and independent read-only full FWSC parent/recovery check for a *separately identified* future device image; optionally combine with the already reviewed FM822 audio profiler **only if** memory/CPU reserves and live UI are safe.
3. Ask owner for approval of the **specific** image after a complete working FM821 rollback and sound/project backups. Hardware rollout must verify voice/FX audio deadline, 16 drum + A/B/C + DX7/Bass restore, interrupted links and partial write failure without repeated restore of user data.
4. After the single gesture workflow is truly functional, measure actual 32-byte chunk ACK RTT, redundant bank double-read/identity/reopen costs and progress UI stalls; optimise protocol speed without skipping physical CRC/readback.

## B170 pure Companion-side wire codec (also added)

`companion/bboy_beta170_restore_lease_wire.py` now builds/checks 7-bit 0x06 SysEx packets for START/ITEM/ARM/NEXT/STATUS and validates decoded reply nonce, operation, status, phase, cursor and checksum. It computes the exact same 12-byte per-item CRC32 manifest as the C firmware, enforces consecutive drum whole-bank CRC chaining, and deliberately emits **no automatic ARM packet** as part of `plan_packets`. It performs zero MIDI/USB/installer calls and is NOT wired to the existing 1.3.11 restore UI. Its 11 offline protocol tests pass independently.

## Additional release blockers discovered during source review

- A physical batch-authorisation screen should show the **number of bank targets** and require an unambiguous owner gesture for this exact manifest, not silently broaden a routine HOME+SELECT action into 20-bank consent. The prototype checks a real chord but does **not yet display the plan**.
- The C device lease uses per-item CRC32, not the host B168 model's SHA-256 before/after snapshot and unique hardware ID. A full Companion scheduler must bind trusted device identity, original complete backup and authentic on-wire challenge before enabling live use. Host-controlled flags never authorise NOR.
- USB06 ABORT revokes **permission for further planned BEGINs**, but an already-erased one-copy NOR sector cannot be rolled back atomically. The current firmware receiver may still be completing the already-accepted in-flight transaction. Do not call this a recoverable/cancellable write mid-erase; actual power-cut and transfer-interruption recovery MUST be independently proven. Keep per-item irreversible-write UI warnings.
- A complete full-app Companion 1.3.12 restore scheduler is still to be implemented and linked against a real-device capability handshake. The current source-only 0x06 codec is not one-click restoration.
- Absolute timeout and physical proof are validated in a HAL-free C harness. Real Mac native link, actual port enumeration, simultaneous 0x03/04/05 ownership, USB disconnection semantics and bank-gap budget are **not yet independently verified**. Until those gates pass, treat the entire branch as a hazardous research build, **NEVER FLASH**.

After the C source/link review, the next engineering choice is whether the 1,968B available code reserve can accommodate this 0x06 receiver intact. We should **not** reduce the 4KiB protected BBD1 bank gap to make the build pass.
