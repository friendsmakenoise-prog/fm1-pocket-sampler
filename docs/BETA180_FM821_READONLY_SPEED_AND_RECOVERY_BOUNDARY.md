# B180 — FM821 sound-backup speed profiler (READ ONLY, review first)

## What the owner proved with B179

The owner successfully installed the **complete** B-Boy Companion Beta 1.3.12 FM821 Read-Only app, completed the first live backup unattended, and reported **verification successful**, but no elapsed time was recorded. An independently audited owner ZIP contained exact ABC, BK11+BBS1, raw encrypted BBD1, decrypted BN25 BBD1, and editable .bbdk with SHA/CRC consistency. The first capture is therefore valuable and **must be preserved**. It is an application-level sound backup, NOT a device-wide flash, VM, project or bootloader rescue image.

**Never reintroduce M-Flasher** for this owner's nonstandard bootloader: it was previously tried and its standard commands did not work.

## Exact read-only protocol workload

Source-grounded from existing FM821 C receiver and 0x03/0x04 host readers:

| Bank | Read bytes / pass | Read passes | 32-B ACKs total |
|---|---:|---:|---:|
| Sample A | 76,800 | 2 | 4,800 |
| Sample B | 76,800 | 2 | 4,800 |
| Sample C | 76,800 | 2 | 4,800 |
| DX7+Bass BK11+BBS1 | 8,192 | 2 | 512 |
| BBD1: 56×4KiB | 229,376 | 2 | 14,336 |
| **All** | | | **29,248** |

These **29,248 individual, strict synchronous replies** carry **935,936 B** of audio/bank data total, plus SysEx framing and request/answer overhead (not included in the data byte count). A/B/C 0x03 READ_BEGIN/READ_END, DX7 0x04 READ_BEGIN/READ_END, 0x05 CAPS and pre/post FM821 identity probes add small control transactions.

Existing B179 code sleeps **6 ms** after an empty poll, in *all three* bank-reader services. But elapsed time cannot be calculated by multiplying 29,248 by 6 ms as a fact: a reply may arrive on the first poll, different USB/MIDI/OS conditions vary, and multiple empty polls may occur. The user's actual duration is unknown because B179 did not time it.

**Installed 0x05 C contract** in `hardware/ac791n/project/beta126_drum_wire_core.h`: the physical drum READ requires `index<128`, returns exactly **32 bytes**, only permits 56 sectors within original BBD1 `0x5A000..0x91FFF` and requires an idle receiver. No installed larger-READ or pipelined reply contract is established. DO NOT infer a safe 128/256-byte packet or multirequest pipeline from ordinary USB capacity.

## What the B180 branch implements

- `companion/bboy_beta180_fm821_speed_profile.py`: **optional new backend** on top of the known-good B179 modules. Leaves 0x03 ABC and 0x04 DX7/Bass readers **unchanged**. Only lowers the idle poll sleep of strict original 0x05 CAPS/READ requests from 6 ms to **2 ms**, without altering frame size, nonce, sector, chunk index, ACK checksum, timeout (4s×up to 2), validation, two reads per sector, user confirmation or read-only command allowlist. Sends no BEGIN, SELECT, DATA, SEAL, VERIFY or ABORT commands. This could reduce avoidable host latency, but **real hardware improvement remains unmeasured**.
- Conditional arithmetic: if each of **14,336 drum replies** incurs **exactly one** empty poll, reducing each sleep by 4 ms corresponds to **57.344 s** less requested host sleep. This is an illustrative scenario, NOT a prediction or guaranteed saving; A/B/C and DX7/Bass overhead remains unaffected.
- Profiles real B180 duration for sample A/B/C individually, DX7+Bass, BBD1 double-read, whole capture, and 0x05 accepted-ACK mean reply wait, empty polls and retries. No user audio, MIDI messages or song/project details enter timing JSON.
- Reuses `bboy_beta179_fm821_readonly_backup.capture_from_readers`, the existing complete BBD1/BN25 CRC and BK11+BBS1 validators, and `save_snapshot` / `verify_snapshot` unchanged for **seven sound files**. After successful verification, writes a NEW `b180_read_performance.json` sidecar in the verified new backup directory. **Existing B179 manifests and data remain byte-identical to original B179 format.** The sidecar reports timing, not an independently signed evidence chain. It is optional supplemental metadata, not evidence of 2 separate raw read transcripts.
- `companion/bboy_beta180_fm821_backup_ui.py` extends the existing full **B179** RecoveryPanel (itself extends Quick Compare, Portable, Restore and full Crate); adds a clearly labelled **B180 timed READ ONLY** button, explicit experimental-opt-in confirmation, progress with elapsed time and final per-bank timing summary.
- `scripts/install_beta180_fm821_complete_companion_v1313.py` checks the exact owner-installed full B179 **1.3.12** Mac app including inherited latest Crate UI and its pinned FM821 firmware. It clones it to a **new 1.3.13 Timed Read-Only Complete** app. Every old Python module except the one approved RecoveryPanel import, every historical/current FWSC asset, and the original native executable before signing must match byte-for-byte. The existing trusted Mac signer signs **only the cloned app**, with strict post-sign verification, and no overwriting of 1.3.12. The parent app is also signature-verified before the clone. A preflight never contacts hardware.
- `scripts/beta180_fm821_readonly_performance_preflight.py` can print source-only read workload (**--model**) or verify an existing B179/B180 *snapshot folder* (**--verify path**), without altering the folder or contacting the device.
- Host-only tests simulate exact 0x05 valid and corrupted replies, wrong nonce, out-of-range index, timeout/retry and write-opcode rejection; double-read all 56 original BBD1 sectors; verify the original B179 archive format; check timing sidecar and full-app clone; prove bad signatures and altered parent code are rejected. No new physical firmware package, firmware write, flash readback or bootloader code.

## Safety & real-world status

1. **Already physically proved:** first B179 backup completed on owner's FM821, and archive checksum/BN25/sample-content validation passed. Keep that original backup unchanged and copy it independently.
2. **Not yet physically proved:** B180's new 2-ms host polling and its timing report. CI success alone cannot establish Mac CoreMIDI timing or compare actual runs.
3. **Not included:** current BBP1/BBP2 project, ROM bootloader, chip ID, flash key, VM, FX, song restoration or entire flash image. Projects need separately verified Companion backups.
4. **Still blocked:** ROM-light B177 installation. The 56 drum sectors are within the single JLFS app-CRC coverage; BN25 CRC-neutral final states still have interrupt hazards. Real recovery on this owner's nonstandard bootloader is **unknown**, and M-Flasher has already failed. No flash approval implied by a sound backup or a faster read.

## Mac review commands (after CI green)

First inspect source and verify existing backup **without another hardware transfer**:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm821-b180-backup-read-speed-profiler
# If the branch exists locally: git switch feature/fm821-b180-backup-read-speed-profiler
# then git pull --ff-only origin feature/fm821-b180-backup-read-speed-profiler

python3 -m unittest discover -s tests/beta124 -p 'test_beta180*.py' -q
python3 scripts/beta180_fm821_readonly_performance_preflight.py --model
python3 scripts/install_beta180_fm821_complete_companion_v1313.py --preflight
```

After source preflight and **separate owner approval** for another app-only test:

```bash
python3 scripts/install_beta180_fm821_complete_companion_v1313.py --install
```

This command installs only a **new Mac application** with B180's optional read-only backup UI; it does NOT initiate a backup, restore or firmware transfer. The owner can open it and choose when to run a physical read-only timing test. If the new 2-ms poll proves unreliable, immediately keep using the already-tested **1.3.12 B179** app and its verified backup. Do not automatically retry or authorize physical writes.

## Independent recovery track (NOT solved by B180)

Continue auditing the exact in-app FM821 backup/restore protocol and project storage layout; preserve verified custom-BBD1 and song copies; determine an independently usable rescue route compatible with the **nonstandard** owner bootloader before attempting any B177 ROM-light firmware. Never use an app-level MIDI read as a claimed full-flash rescue. Do not use M-Flasher for this owner without genuinely new evidence and explicit consent.

**Release decision: B180 read-only source review; B177 DO NOT FLASH; installed FM821 and current B179 1.3.12 unchanged.**
