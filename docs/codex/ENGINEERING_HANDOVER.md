# FM-1 B-Boy Edition — engineering handover

**Historical as of 2026-10-29.** For current firmware, active branch, Companion and next command, see [CURRENT_STATUS.md](../CURRENT_STATUS.md). Do not execute historical tasks or assume historical installed firmware is current. This is a consolidation of project conversations and inspected repository/Stage AS files. Where a claim comes from earlier reports rather than current hardware/source verification, it is labelled accordingly. **Current machine and working tree remain the authority.**

## 1. Mission and priorities

Turn the tiny M-VAVE FM-1 (AC791N/WL82, JieLi) into a self-contained hip-hop-centric sampler/groovebox: three chopped sample phrase tracks A/B/C, 16-pad drum sequencer, expressive polyphonic six-operator FM synth with DX7 sounds, monophonic bass synth, reliable multi-lane sequencer, inserts/send FX, mixer/sidechain, and a macOS Companion that edits, backs up, transfers and swaps content **without rebuilding firmware**.

The immediate user-requested priorities, in order:

1. **Safely restore a bootable feature-development path**, protecting FM-1_793 and M-UPGRADE recovery after FM-1_795 failed to boot.
2. **Hot-swap user Samples A/B/C from Companion over USB-MIDI**, retaining project/chops/sequences/FX where possible, with real audio backup and persistence after power cycle. Start with blank projects / authorised replacement.
3. **Replace individual drum samples on 16 pads**, preserving pad identities and existing sequences/mutes/steps; kit backup and restore through Companion.
4. **Swap DX7 `.syx` FM banks** without reflashing, targeting the Lean50 ~50 selectable presets and support for previously existing DX7 presets / editable parameters.
5. **Swap bass sound/preset library** without reflashing, preserving projects and editability.
6. **Desktop project save/restore containing actual sample audio** plus chops/steps/FX; device project saving must eventually be ownership-safe. Storage-use meter and flexible/shared phrase pool later.

User wants fast integrated delivery over the next day, but never at the cost of another uncontrolled brick; no promise of unattended work or fixed hardware delivery dates. **Functionality ahead of aesthetics** (B-boy/old-school hip-hop UI reskin deferred), no repeating audits whose answers are already known. Mac preferred; ZIP + four Terminal lines was the historical delivery mechanism until shifting to Codex editing files directly.

## 2. Device, controls, toolchain, repo

- **Hardware:** M-VAVE FM-1; chip family AC791N/WL82. Physical 27 keys, simultaneous notes; seven non-click encoders: SELECT, ALGORITHM, K1/K2/K3/K4, PRESETS. Buttons: OCT−/OCT+, FX, SEL, ENV, LFO, EDIT, GLO, HOME, SAVE, ARP, SEQ, PLAY/STOP, REC. LED selection/on-off/mute behaviour important.
- **Host:** macOS on Apple Silicon; Docker and local JieLi `pi32v2` compiler/linker; official M-VAVE V15 firmware is the authentic patching source. Git checkout `~/Documents/GitHub/fm1-pocket-sampler`; remote private `friendsmakenoise-prog/fm1-pocket-sampler` on `main`. Ubuntu QEMU VM for recovery; tools `usbutils`, `lsscsi`, `sg3-utils`, `python3`, `jl-uboot-tool` and clone `~/fm1-backup-tools` were installed historically; verify paths.
- **Repo (observed 2026-10-29):** root dirs `assets/`, `companion/`, `core/`, `desktop/`, `docs/`, `hardware/`, `sample_banks/`, `scripts/`, `tests/`, `third_party/`, plus legacy Companion release folder. Root has many historic README, changelog and overlays. Root `README.md` and `hardware/ac791n/README.md` are **stale**: they still describe Beta 2.2. Root `.gitignore` only covers `build/`, `.DS_Store`, `**/.DS_Store` (inspect any changes before editing). `AGENTS.md` did not exist upstream before this handover.
- **Relevant source locations:** `hardware/ac791n/tools/build_beta905_stageah.py`, `hardware/ac791n/tools/beta905_stageah_controls.py` (source router), `hardware/ac791n/tools/beta903_stageac_controls.py` (USB receipt integration), `hardware/ac791n/tools/build_beta43.py` (actual link lineage), `hardware/ac791n/beta3/app.ld` (linker), `hardware/ac791n/project/` (native adapters, storage), `companion/bboy_assetproto.py`, `companion/bboy_swap_staging.py`, `companion/bboy_devicelink.py`, `companion/bboy_crate.py`, `companion/bboy_projectsync.py`, `companion/bboy_projectfile.py`, `companion/BBoyNativeHost.m`, `scripts/build-beta905-fm793-macos.sh`, and later `scripts/run-stageam-macos.sh`, `run-stagean-macos.sh`, `run-stageao-macos.sh`, `run-stageap-macos.sh`, `run-stageaq-macos.sh`, `run-stagear-macos.sh`, `run-stageas-macos.sh` when present.
- **Link/build historic gotchas:** Compiler emits two legacy `FM-1_994` strings which subsequent packaging should promote to release identity; a Stage AO packager mistakenly expected `FM-1_793` and stopped. Old `BB46_FACTORY_NAMES` and `bb65_undo` unused-variable warnings are familiar and non-fatal. Link scripts have protected ELF code/RAM ceilings, image packaging applies UFW/JLFS integrity. Never disable identity/layout guards to get a green report.

## 3. Hardware-proven feature baseline (history)

- **FM-1_778** Beta 8.7.4 installed on actual unit; confirms 775-style LED refresh, appropriate per-page LED on/off, fixes to sequencer chop playback, compressors and sample handling. `FM-1_775` LED protocol preferred; half-glow PWM and faster flicker abandoned to save bytes.
- **FM-1_790** user tested project SAVE/LOAD and power-cycle persistence; Companion could back up/reload project and FX settings. **This is evidence of behaviour, NOT evidence that journal address ownership is safe.** Journal code at `0xA0000..0xA3FFF` conflicts with OEM VM.
- **FM-1_791** BBX1 receipt service on physical hardware was validated. **Stage AD Companion v0.14.37** reportedly completed a full Sample A transfer (76,800 bytes) to RAM receipt; no hardware NOR activation.
- **FM-1_793** Stage AH review-only package, based on earlier feature-rich synth/sequencer builds, independently audited 35/35 offline. User confirmed it was the firmware already running on the unit, and restored it after FM-1_795 failed. **It boots and works as at 2026-10-29.** Its experimental inherited VM write path means don't use on-device SAVE until ownership resolved. Recovery success doesn't mean every feature was newly retested that evening.
- **FM-1_795** Stage AQ compiled with USB/storage bridge; firmware checks passed. **User accidentally flashed it and it would not boot**. Linux Ubuntu detected JieLi USB `4d4a:4155` (USB Composite/MIDI OTA), then original updater M-UPGRADE successfully reinstalled FM-1_793. Root cause of failure is NOT independently confirmed.
- **FM-1_796** Stage AR successfully built and internally audited; review-only, not hardware tested. 22/22 reported offline checks passed. DO NOT FLASH. Firmware image SHA-256 in report: `edd6cc204e4156d599e9b5a44dcaca954c7c1b7d544f0a9d38aee76fd1bdb600` (verify actual bytes).

### Existing musical behaviours to protect

- **Sampler A/B/C:** manual chops, linked chops, trim, zoom/centre, per-chop level, gated/one-shot/loop audition; 27 keys on hardware, up to 24 chops per sample track; GLO linked chop toggle, SEL hold undo; three independently sequenced sample channels.
- **Drum track:** 16 pads, separate per-pad sequence lanes and volume, STEP first press selects pad/second writes (proved in FM-1_754), mute LEDs on=audible/off=muted, record/navigation/transport.
- **FM synth:** six-operator synthesis, 128 historical presets (Lean50 later culled internal bank to ~50), six-voice polyphonic chords, mono/poly, ARP/chord, ENV and operator edit, performance page. Verified 6-voice + sequences CPU peaks historically tolerated; preserve audio headroom and avoid pops/glitches.
- **Bass:** monophonic engine, own sequencer with consistent transport/header, note lengths, arp-to-sequence, ENV and EDIT, presets including Acid Bite, DX Slap, Punch 808, Wood Bass, FM Growl, Garage Reed.
- **Sequencer:** independent tracks A/B/C/DR/FM/Bass, clock/click/tempo, quantise per track, count-in, overdub/overwrite/wait, HALF/DOUBLE during playback, note-hold capture, undo, single drum selection safeguard; poly/arp recording avoids pre-arp chord burst.
- **FX/mixer:** insert filter + LFO, bitcrusher, tuned delay send, master and drum bus compressors, ducking source from drums, track mutes/mixer, project FX recall. Beat Repeat deliberately REMOVED to free space; do not resurrect it. Desired single master sidechain rather than many separate duckers.
- **UI:** simple clear page-specific LED status per 775 timing, no PWM dim experiment, B-Boy graffiti splash (later request +~1 sec), avoid layout overlap such as REC/OVR/WAIT over bass title. Desktop B-boy/retro aesthetic overhaul **deferred** until function is working.

## 4. Firmware geometry and actual storage uncertainty

The AC791N has a **1,048,576-byte** SPI NOR (from previous 1 MiB dumps); not all addresses are user-owned. Geometry below comes from prior independent package decoding and Stage AS report, **not a license to write**.

| Region/detail | Observed / proposed role | Safety note |
|---|---|---|
| `0x00000..0x03FFF` | Stock boot head | Must remain byte-for-byte stock unless specifically proven otherwise |
| `0x04000...` | JLFS application and resources, firmware-dependent | Relinking, crc/length and XIP matter |
| `0x1B296..0x53695` | Original A/B/C embedded sample content in earlier FM-1_793 package | Shares app sectors; NEVER erase these in place |
| `0x80000..0x92FFF` | **Proposed** 19-sector Sample A partition in Stage AO/AQ/AR | Overlaps old application's coverage; only exists in *repartitioned review* images. Not safe/free on installed 793 |
| `0x93000..0xE8FFF` | Vendor VM ownership descriptor in reports | Treat as reserved; verify exactly with raw stock image / OTA partition map |
| `0xA0000..0xA3FFF` | Experimental B-Boy project journal from earlier builds | **Inside vendor VM**; disable writes until ownership proven |
| `0xA0000..0xDBFFF`, `0xDC000..0xDFFFF` | Sloop/other reference branch sample/preset slots | Conflicting with VM; not a granted free pool |
| `0xE0000..0xE5000` | OTA-related area cited by generic Sloop driver | Do not assume available for user banks |

**Key boot layout differential:**

| Field | FM-1_793 (hardware boots) | FM-1_796 (unapproved) |
|---|---:|---:|
| Application end | `0x920DC` | `0x7B220` |
| App bytes | 581,564 | 487,680 |
| `cfg_tool.bin` start | `0x920DC` | `0x7B220` |
| `cfg_tool.bin` end / app area end | `0x9225B` | `0x7B39F` |
| Sample A stand-alone region | none proved | `0x80000..0x92FFF` proposed |

Stage AS authentic-package comparison proved unchanged outer flash extent, boot head, non-flash payloads, OEM descriptors and sample audio contents, but **boot compatibility was NOT established**. The causes could include boot-loader assumptions about app-area length/cfg position, encryption/XIP address mapping, startup new validation/code, or another source change. No root cause selected without actual evidence. Look for non-destructive read-only boot diagnostics or bootloader format validation; hardware experimentation needs prior consent and recovery plan.

## 5. BBX1 transport, storage and swap semantics

- USB-MIDI BBX1 SysEx body prefix `7D 42 42 02`. Distinct from old project protocol version `...01`.
- Opcodes from existing `companion/bboy_assetproto.py`: `0x10` CAPS, `0x11` BEGIN, `0x12` DATA, `0x13` VERIFY, `0x14` ACTIVATE, `0x15` ABORT; Stage AR `0x16` read-only status. Out-of-order data, wrong nonce, CRC/corruption and expired sessions must be rejected. Check actual firmware opcode dispatch against the host packet planner; a name appearing in image is not execution proof.
- Reference phrase format: each of A/B/C **76,800 bytes, 8-bit G.711 μ-law at 14,400 Hz = 5.333 s**. MIDI chunks **32 bytes**, exactly **2,400 DATA packets** per slot. Stage AS `bboy_swap_staging.py` currently accepts PCM WAV (8/16/24/32-bit) or exact-sized `.ulaw`, converts/downmixes/trims or zero-pads; it is **not** general AIFF/MP3 decoding yet.
- Stage AM prototype storage: one **76,800-byte** audio plus **1,024-byte** header in 19×4,096 NOR sectors, at proposed `0x80000..0x92FFF`; header/CRC and commit marker guard; physical addressing/erase/program readback, power-cut recovery and playback enable must align with AC791N SFC/XIP encoding. A one-copy erase cannot guarantee the previously installed sample survives a power cut; document rollback limits and backup requirement.
- Companion swap prompt agreed earlier: **Back Up & Replace / Replace Anyway / Cancel**. First hardware activation should demand a **verified complete backup with the real audio** and reject unbacked writes; implement user-facing choices without unsafe default authorisation. Blank project first, later project-safe swaps/migration. Backups must include sample bytes + chops/steps/mutes/FX/project state, not merely filenames or SHA metadata. Verify reimport/restore from backups.
- Host Stage AP: 18/18 checks passed on owner's Mac; 2,400 real Companion packets drove Stage AM C code against simulated NOR; verified erase, commit, CRC, interrupt, nonce, timeout and simulated playback invalidation. **This did not test physical NOR or activate on-device audio.** Stage AR source adds status `0x16` and code-level validity transitions; writes permanently compiled OFF.
- Stage AS Companion asset staging is implemented as a **local/offline library+CLI**, with tests **29/29 PASS** and `hardware_transfer_enabled=false`: `companion/bboy_swap_staging.py` plus `bboy_assetproto.py`, `tests/stageAS/test_swap_staging.py`. Supports phrase preparations, per-pad source WAV archive (pads 1–16), DX7 Yamaha 32-voice bulk `.syx` parse/checksum (two banks to supply at least 50 voices for later selection), bass JSON archiving and actual-audio ZIP backups. **Not yet connected to desktop GUI or live firmware**. DX7 bank parser is not the same as mapping imported voices to actual synth patch memory.
- 16-pad drum swaps need device-side memory map/metadata ownership, codec transfer, immediate pad preview/sequence retention and backup. **No verified physical drum storage slot yet.** Avoid claiming Stage AS archival equals hardware support.
- 50-voice FM target replaces historic 128 preset internal bank; original M-VAVE FM sound bank desired as switchable option, with edit capability. Ensure `.syx` VMEM/VCED mapping and bank selection are compatible with the actual synth engine, not simply saved as files.
- Bass preset content currently similar-sounding; preserve edited values/projects, provide switchable libraries; beware that JSON archive isn't a device patch serializer.
- Flexible combined A/B/C sample pool, >5.33s total, long desktop recording (1 minute), audio stretch and automatic split across A/B/C with marker controls are future work **after** core swap/persistence. Storage meter should reflect real flash ownership/capacity, not theoretical unused `0xFF` bytes.

## 6. Companion desktop history

- Mac app uses native host/Objective-C bridging and Python modules. Companion v0.14.29 matched FM-1_778. v0.14.35 connected to FM-1_790, project save/reload and backed-up actual settings. v0.14.37 was used to test a BBX1 complete 76,800-byte receipt (RAM, not flash).
- The existing waveform editor supports start/end selection, transparent highlight, zoom, slots A/B/C, MIDI identity/version check, desktop sample recording using Audient EVO4 loopback channels 3/4, and save/load. User preferred left click for start, right click for end, waveform visible beneath selection. Summed-mono 3+4 recording is desired.
- User desires quick WAV (eventually AIFF/MP3) import, trim preview, batch swap, kit mapper, soundbank list, storage meter and reliable audio-inclusive project backups. **Use current GUI; do not perform stylistic redesign yet.**
- The on-device SAVE physical button use is under consideration; avoid remapping until owner approves final mapping.

## 7. Key development checkpoints and files

| Stage | Reality / evidence | Main output |
|---|---|---|
| Beta 4.4/FM-1_940 | Hardware sequencer/timing baseline; early FM sustain issue | Historical fallback |
| Beta 7.3.1/FM-1_754 | Hardware proved drum STEP first-press selection protection | Behaviour to preserve |
| Beta 8.7.4/FM-1_778 | User installed; LED timing/chop fixes sound | Optimised controls |
| FM-1_790 | User confirmed project persisted after power cycle | Historically functional journal with unsafe VM ownership |
| FM-1_791 / Stage AC, AD | BBX1 USB receipt physically tested; full A accepted to RAM | Existing receiver and Companion packet workflow |
| FM-1_792 AF | Experimental voice dedup; prior tests/audio regressions fixed iteratively | Source lineage |
| FM-1_793 AH | Verified package, now physically boots after recovery | Current hardware baseline |
| AM | 19-sector sample A transaction host test PASS | `bba_slot.c/.h`, `bba_bbx1.c/.h`, tests |
| AN | Mac JieLi link success; no firmware package | Linker integration baseline |
| AO | FM-1_794 boot-partition packaging; FIX1 identity, FIX2 restore B/C | Repartitioned **review-only** candidate |
| AP | 18/18 user's Mac host integration | Real packet planner → simulated NOR |
| AQ | FM-1_795 linked, packaged, **failed physical boot** | Unapproved firmware bridge |
| AR | FM-1_796 linked and package audited, 22/22 offline checks | USB status, replay gate, **writes OFF** |
| AS | Final differential and 29/29 Companion staging tests | Stage AS ZIP + `bboy_swap_staging.py`; still no actual live swap |

**Stage AS exact prior test command:** `bash scripts/run-stageas-macos.sh`. It writes `hardware/ac791n/build/stageas_final/StageAS_Final_Gate_Report.json`. If this script/files are not in Git, inspect local checkout and stage source ZIP before claiming missing.

**Source bundle provenance:** Stage AS was distributed as `FM1_BBoy_StageAS_FinalBootGate_SwapStaging_SOURCE.zip` and includes SHA-pinned FM-1_793/_796 test fixture firmware packages; these are **reference fixtures, never device installation candidates**. Previous Stage AQ/AR `.fwsc` file names include `REVIEW_ONLY`. Keep full original firmware and audit reports separately from tidy source entrypoints.

## 8. Recovery and safeguards

- Incident 2026-10-29: `_795` accidentally installed after a source packaging audit; FM-1 did not boot normally. Ubuntu QEMU VM showed JieLi USB `4d4a:4155` on `lsusb` (normal USB composite MIDI / OTA mode); no `/dev/sg` FM-1 mass-storage device was found. The stock M-UPGRADE procedure installed `_793` and hardware boot/audio was confirmed. **This recovery method worked once, but is not guaranteed for future failures.**
- ROM-level bootloader mode `4c4a:8057` was discussed as a potential fallback but was **not** needed/verified in this incident. Do not assert that the Linux unbricker is tested end-to-end.
- Historical full 1 MiB double-read backups were reported at `~/Documents/FM1 B-Boy/Full Flash Backup/flash-read-1.bin` and `flash-read-2.bin` with SHA-256 `9bacab62d5de88547ab6e5b8082084b448886edafd2e8fe4559dbe97de88c1bd`; **verify actual files and hashes on Mac before relying on them**. Official stock V15 image is separately held by the user.
- Require explicit human flash approval in each release, and install only a correctly named/hashed approved release. Prefer a release label in the filename **NOT_FOR_FLASH / REVIEW_ONLY** when unapproved. Maintain rollback copy of working 793 and stock V15.

## 9. Known architectural risks and decision points

1. **Boot regression** of FM-1_795: unresolved. Stage AS only identified differences. Need isolate source + relocation + XIP/CRC/partition interaction without touching device automatically.
2. **Persistence ownership:** existing `0xA0000` journal collides with OEM VM; do not reuse as free space. Need safe project persistence/migration without losing user data.
3. **Physical write adapter** and AC791N encryption/address-aware XIP still not proven on actual flash. Hard gate OFF. Sample A playback validity must invalidate *before erase* and revalidate after committed CRC, with restart/powercut recovery.
4. **Capacity:** FM-1_796 Stage AR report linked app 487,680 B against 491,232-B reserve budget (3,552 B slack), RAM 93,824/98,304 (4,480 B slack), fast RAM 4,460/24,576. These are specific to that build; measure each new link. Sample pool original goal ~233,472 bytes A/B/C total incl padding, but secure ownership of all three has NOT been proven.
5. **Tests vs reality:** native C and Python tests validate protocol/commit semantics, not linked correct physical USB ISR, XIP, CRC timing, audio mix/no-click, power loss, nor owner backup authority.

## 10. Engineering style and deliverables

- Inspect source, resolve ownership and boot faults using evidence, then **make code changes**, don't spend another round solely writing abstract proposals.
- Build an integrated product vertical slice: Companion import/preview/backup → CAPS/backup authority → transfer → committed slot → verified playback → power-cycle validation (last two after authorised physical test).
- Add unit + integration tests, memory/link maps, deterministic firmware diff reports and compatibility checks. Keep tests fast; run slow full checks at final release gate. Capture clean Git commits and feature notes.
- Produce an easy-to-follow human report: what works on host, what is linked, what remains hardware-only, exactly why any flashing is blocked, and exact safe next steps.
