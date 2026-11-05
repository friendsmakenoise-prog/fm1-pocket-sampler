# Beta 1.2.3 / FM812 — Dual DX7 + Bass NOR bank

**Current owner hardware status (5 November 2026):** FM812 is installed,
boots, and owner reports that all restored sounds are working. Sample
A/B/C have been restored from **earlier original sound files** (NOT
necessarily the exact A/B/C archive captured immediately before FM812).
Custom DX7 voices at presets 001 and 002 both sound correctly on FM812.
The owner reports the other functionality is working too; the report
does not enumerate a ten-preset Bass playback sweep, individual bank
SHA readbacks after this restore, or post-restore power-cycle persistence.
Previous FM811 is retained as the known-good rollback, not installed.
No standalone app, redesign, additional NOR sectors, or new 0x04 USB
protocol changes.

## Owner Mac combined-build checkpoint (5 November 2026)

Owner reports a real JieLi linked and independently checked initial
DX7+Bass FM812 candidate: **346,992 → 339,216 application bytes
(7,776 bytes saved)**, 3,824 bytes RAM remaining, bootloader/CFG/VM
unchanged, initial candidate SHA-256
`2c29456d7b2d868bd78fdd7e0497678911c8db48453b88fa8bbae349288c168d`.
The native linker emitted eight warnings; their text has not yet been
independently reviewed.

**Important: this SHA is NOW SUPERSEDED.** The host Bass extraction
initially failed because the original `bb65_patch()` function calls
`bb691_apply_bass()`, but the offline compiler harness had omitted
the original operator-edit helper. We fixed the harness to compile
the exact helper with factory UNSET edits and added a native fixture
test. We also preserved the `bb691_apply_bass()` override in the
actual FM812 NOR-backed Bass note path (required for Bass editing and
project SAVE/LOAD). **Rebuild the combined candidate and rerun
independent preflight after fetching these fixes.**

The Companion `--check` refused because the native-generated
1,550-byte Bass seed was absent. This is an intended safety stop.
Do not bypass the seed integrity gate or upload a combined BBS1 bank
to FM811; run the fixed `beta123_extract_bass.py` first.

## Owner's revised Mac validation — 5 November 2026

A second native JieLi build was executed after restoring the Bass
operator-edit overlay and fixing the authentic ten-voice seed extraction.
The owner reports **FM812 DX7+Bass JieLi link PASS, independent FWSC
preflight PASS, and full Beta 1.2.2 Companion-to-FM812 compatibility
check PASS**. Measured results:

| Check | Owner's observed result |
| --- | --- |
| Linked FM811 application | 346,992 bytes |
| Linked corrected FM812 application | **338,992 bytes** |
| Linked application savings | **8,000 bytes** |
| Remaining RAM | **3,824 bytes** |
| Generated FM812 FWSC SHA-256 | `e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa` |
| Independent preflight | PASS |
| Vendor boot/CFG/VM and nonflash members | Unchanged |
| Full Companion `--check` | PASS (read-only) |

The earlier 339,216-byte FM812 image and its digest are **superseded**.
The 8,000 bytes are linked *application space*, not additional writable
NOR audio sectors. Native tool output is reported by the owner; the
compiled binary has not yet been uploaded here for independent examination,
and FM812 is not hardware-tested.

**Next gates:** prepare the first combined BK11+BBS1 NOR bank *offline*
from the stored FM811 DX7 backup plus the verified 1,550-byte factory
Bass seed; optionally build/verify the nonflashable A/B/C+DX7+Bass sound
pack; install a **separate** full FM812 Companion clone and verify it
launches without affecting FM811. No device flash or NOR writes until
those checks pass. Check the native linker warnings before the trial.

## First full Companion launch and bank validation — 5 November 2026

The owner provided a screenshot of the **separate full FM812 Companion**
running with the existing full tab set and the new `FM812 BASS — 10
REPLACEABLE FM VOICES` panel visible inside **Bank Transfer**.
All ten Bass targets are offered (the screenshot shows preset 01 ROUND).
The complete A/B/C + DX7 user interface remains present.

The standalone combined bank file
`~/Documents/FM1 B-Boy/Factory Sound Packs/FM812_Combined_Original_Bass.bin`
is selected and the app reports **VALIDATED OFFLINE: 50 voices,
8,192 bytes, SHA-256 beginning `094120696ccf1f4d92ba`**.

**Evidence boundary:** This screenshot proves the new UI opens and the
selected combined image passes local inspection. It does NOT confirm
physical FM812 firmware installation, a NOR transfer, boot-time Bass
playback or full factory-pack ZIP verification. The owner has not yet
reported those events. Installed FM811 remains the known-good checkpoint.

## Final native warning triage and FM811 rollback-file check — 5 November 2026

The owner ran `python3 scripts/beta123_fm812_with_bass.py --package-review-only`
with stderr captured and `beta123_bass_preflight.py`, then checked the
FM811 rollback file using `ls -lh`. The real linker completed
successfully at **338,992 app bytes, 8,000 bytes reclaimed, 3,824 bytes
RAM free**. The independent preflight again returned PASS and verified
the FM812 SHA-256
`e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa`.

The **eight FM812 compiler warnings** were inspected:

- 2 × `-Wmissing-braces`: inherited from
  `hardware/ac791n/project/stagebf_onecopy.c`, zero-value struct
  initialisers; also present in the FM811 baseline build.
- 1 × `-Wunused-const-variable`: legacy `BB46_FACTORY_NAMES`;
  also in FM811.
- 1 × `-Wunused-variable`: `bb65_undo`; also in FM811.
- 4 × `-Wunused-variable`: locals `op`, `p`, `u` and pointer `b`
  remaining from the removed DX7 packed-voice decoder in FM812.

**Review verdict:** All eight are nonfatal unused-variable/initializer
style diagnostics; none shows a type mismatch, invalid memory operation,
broken bank parser or flash-layout error. The original source leftovers
can be tidied in a future build; altering this verified image merely to
remove compiler warnings would change the candidate hash and require
another native build/preflight.

The FM811 recovery firmware
`hardware/ac791n/build/beta110_fm811_review/BBOY_Beta_1_1_0_FM-1_811_ABC_DX7_REVIEW_ONLY_DO_NOT_FLASH.fwsc`
was confirmed present as a regular 684K local file. File *existence*
is not byte-exact verification; separately check its original release
SHA-256 before a rollback if required. The previously double-read
four NOR banks remain archived, and the separate FM812 Companion has
visually launched with the combined 8KiB DX7+Bass bank locally validated.

**Release decision:** compiler and independent binary checks are
sufficient for an owner-directed *controlled trial*, not a claim of
physical FM812 success. Keep PR #3 draft, preserve the original FM811
firmware and sound backups, and do not send a BBS1 bank until FM812
actually boots and reports firmware identity FM-1_812.

## FM812 FIRST PHYSICAL TRIAL — FAIL: ALL NOR AUDIO SILENT (5 November 2026)

**Owner-observed hardware result:** FM812 was installed successfully
enough to reach the device interface, but **all A/B/C sample playback is
silent, all DX7 synth voices are silent, and Bass is silent**. Unlike
the intentionally silent Bass path before BBS1 provisioning, silence of
A/B/C and the previously working DX7 bank is a **critical regression**.
No physical combined-bank upload or successful FM812 NOR playback has
been reported.

**Release/flash status: BLOCKED.** Do not merge PR #3, issue further FM812
flashes, or send DX7+Bass BBS1 bank writes pending root-cause isolation.
This failure invalidates any claim of hardware-ready sound functionality
despite linker/preflight checks. A linked .fwsc preserving manufacturer
boot/CFG/VM sections does NOT establish that M-UPGRADE preserved writable
NOR in the separate sound sectors.

Leading hypotheses, not yet distinguished:
- M-UPGRADE erased/rewrote NOR sound-bank sectors during firmware update.
- FM812 now fails the shared boot-time flash_ok/raw-XIP/bank validation
  pathway, so existing physical NOR bytes are present but unmounted.
- Less likely but not excluded: a broader audio-pipeline regression.

Next **read-only** action (with transport stopped and Companion closed):
```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta123-dx7-nor-only
python3 scripts/beta123_fm812_readonly_triage.py --port Felucca --slot A
python3 scripts/beta123_fm812_readonly_triage.py --port Felucca --slot DX7
```
Each command checks firmware identity, executes the existing *read-only*
verified NOR bank protocol and compares the physically returned bytes to
the user's exact saved FM811 bank SHA. `MISSING_OR_INVALID` means the
firmware no longer recognises a valid owned bank, NOT that the NOR is
proved erased. `EXACT_BACKUP_MATCH` indicates that data survived and
the fault lies downstream (boot mount/audio). `READ_FAILED` means the
read path or USB communication is failing and should be checked before
considering any restore.

The owner has a double-read, byte-exact saved FM811 NOR archive from
2026-11-04 and the FM811 rollback image. Neither should be overwritten.
**Rollback firmware alone cannot restore erased bank content.** Any
subsequent firmware rollback or bank restoration is a separate conscious
hardware write and requires explicit owner approval after diagnostics.

## FM812 physical read-only results — 5 Nov 2026, 14:39 UTC

**Owner verified** the separate FM812 hardware trial is still producing
audio from **drum pads and metronome**, but A/B/C sample playback and
DX7/Bass voices are silent. The read-only field triage was run against
firmware identity `FM-1_812`:

- The A sample `0x03` protocol returned **MISSING_OR_INVALID**;
  no live audio bytes were read or changed.
- The DX7 `0x04` protocol returned **MISSING_OR_INVALID**;
  no live voice bytes were read or changed.
- Samples B and C have been reported silent but their read protocols
  have **not yet been separately checked**.

**Do not confuse the four simulated unit-test messages printed earlier
(`A EXACT_BACKUP_MATCH`, `DX7 MISSING`) with device results.** Those
come from mocked byte streams in `test_fm812_readonly_triage.py`.
Only the subsequent two `python3 scripts/beta123_fm812_readonly_triage.py`
invocations accessed the actual FM-1, and **both returned missing/invalid**.

Source review confirmed `bk11j_receive()` checks the complete BK11
CRC/voice bank *before* accepting READ_BEGIN; the sample `bf_readback_begin()`
also checks a valid complete BBF1 header and audio CRC. Therefore neither
MISSING result proves NOR is erased; bytes can remain but fail validation.
The boot-time A/B/C `bk9_validate_at_boot()` and DX7 `bk11k_boot_mount()`
further require functioning `flash_ok`/raw-XIP. The physical sound output
working through drums/metronome substantially narrows the fault to
NOR content/recognition rather than complete output failure.

The UFW `flash.bin` member spans **0x00000..0x92FFF**, while all
B-Boy sound slots are **0xA0000..0xDAFFF**; firmware packager
preservation of `flash.bin` geometry does not establish updater
retention of the separate device NOR/VM sectors. Do not yet claim
M-UPGRADE erased those sectors; device flash state is unresolved.

### Safe next evidence

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta123-dx7-nor-only
python3 scripts/beta123_fm812_readonly_triage.py --port Felucca --slot B
python3 scripts/beta123_fm812_readonly_triage.py --port Felucca --slot C
python3 scripts/beta123_verify_fm811_recovery_inputs.py
```

The last command independently verifies the exact FM811 rollback image,
its official UFW flash-member geometry, all four saved audio-bank hashes
and double-read manifest. These commands perform **no device writes**.
The user must explicitly authorise a later firmware rollback or NOR
provisioning; a missing/invalid state is not permission to erase.

## FM812 NOR field status — 5 Nov 2026, 14:46 UTC; controlled recovery test

**Actual device reads now complete:** A, B, C (BBX2 0x03) and DX7
(BK11 0x04) ALL returned `MISSING_OR_INVALID` under identity
`FM-1_812`. This result is distinct from earlier mocked test output.
Drum pads and metronome still sound normally. A firmware update
may have erased the NOR banks, but the read protocols **validate the
complete bank first**, so erasure is not proven by these results.

The Mac-only recovery-input audit **PASSED**: original pinned FM811
rollback FWSC SHA
`76a5887add7338bda10ae44e6bc902cbc97fb832e4bbaaeb1e1114c53fc2d78c`
and the complete doubly-read NOR archive (A/B/C 76,800 B each, DX7
8,192 B) match their saved manifest and owner-recorded hashes.
The 0x93000-byte firmware flash.bin is separate from the user sound
region at 0xA0000..0xDAFFF; this does NOT guarantee OTA NOR retention.

**Recovery experiment (opt-in, deliberately SINGLE SLOT A):**

1. Keep known-good FM811 rollback image and saved NOR archive untouched.
   Do not reflash again or upload DX7/Bass yet.
2. Close other MIDI apps; stop transport, go HOME. In the already
   installed, separate **FM812 full Companion**, choose **Bank Transfer
   > Sample A/B/C**, select target **A**, and choose the existing backup
   file `FM811_NOR_20261104T225040644528Z/A.ulaw` through
   **Choose WAV/µ-law**. Its SHA-256 must be
   `2696fb8933034962953a8fc309eea8c37f3a6888386c6aa3c1d064c34d4eb53e`.
   Use **Validate prepared sample (offline)** before any transfer.
3. Choose **Back Up & Replace**, NOT **Replace Anyway**.
   Enter the exact confirmation text `BACK UP AND REPLACE A`.
   Follow the existing physical HOME+SELECT confirmation at BEGIN.
4. The FM812 sample client re-reads A: if missing, it sends the
   **legacy empty-only BEGIN 0x21**, *not* an occupied-replace opcode.
   The physical firmware independently scans all 19 sectors (77,824 B)
   of slot A and allows this only when EVERY byte equals 0xFF.
   Foreign/partially damaged/occupied data remains LOCKED. Do **not**
   bypass that refusal.
5. If BEGIN is ACCEPTED, the existing client writes only A, verifies the
   audio CRC, commits its valid header last and performs a byte-exact
   76,800-byte readback. Allow the client to finish fully; then power
   cycle the FM-1 and check whether Sample A makes sound. **Do not**
   transfer B/C or DX7/Bass until A has passed readback AND playback.
6. If BEGIN is LOCKED, CRC/readback fails, the app hangs, or Sample A
   remains silent after a verified transfer and power cycle: STOP. A
   firmware/NOR-state diagnostic or carefully staged FM811 rollback
   is required; don't retry erase/write or assume empty state.

This is an owner-confirmed *hardware write* when deliberately started in
Companion. It has NOT been carried out at the time of writing and is not
a blanket release approval. It is preferable to reflashing immediately,
as it tests NOR programmability and FM812 boot-time mount/playback using
the already proven per-slot protection. The BBS1 combined-bank upload
is still blocked pending successful Sample A evidence.

## FM812 PHYSICAL SOUND RESTORATION: SAMPLE A SUCCESS — 5 Nov 2026

**Owner confirms Sample A restoration using the existing complete FM812
Companion succeeded and physical audio is playing on the installed FM812.**
This is the first direct proof that FM812 can accept a previously
missing sound, write NOR through the guarded 0x03 protocol, and play
the stored A audio. All original four FM811 NOR backup images remain
saved off-device.

The successful A transfer used the read-missing route. Source review
shows the `BG_BEGIN` empty-only command is accepted only if the physical
firmware classifies the **entire selected 19-sector A slot** as completely
FF. This is stronger evidence of erased A sectors than the earlier
MISSING read result, and makes firmware-updater loss of user NOR data
the leading explanation. Other regions B/C/DX7 have NOT yet been proven
erased, although all initially returned MISSING. This is not proof
that FM812's original A failure was an audio-engine bug.

**Not yet reported:** Sample A audio surviving a further power cycle,
physical B/C restoration, DX7+BBS1 upload, or Bass voice playback.
Do not mark any of those as hardware-verified.

Next recommended sequence, one physical write at a time:

1. Power-cycle FM812, confirm A still plays, then use read-only
   `beta123_fm812_readonly_triage.py --port Felucca --slot A`
   to verify the on-device audio equals original A SHA-256
   `2696fb8933034962953a8fc309eea8c37f3a6888386c6aa3c1d064c34d4eb53e`.
2. Use **full FM812 Companion / Bank Transfer / Sample A/B/C** with
   verified `B.ulaw` from original FM811 backup, target B, choice
   **Back Up & Replace**. If missing the existing client uses only
   the original `0x21` empty-only BEGIN; the firmware independently
   enforces full-slot FF. Wait for byte-exact readback, reboot and
   verify B audio; **stop** if locked/invalid/partial.
3. Repeat for `C.ulaw`, target C, same independent confirmation,
   readback, reboot and listening gate. Do not send B/C together or
   bypass refusal for a nonblank unknown slot.
4. When A/B/C sound/play/persist, select the already prepared
   `FM812_Combined_Original_Bass.bin` in full FM812 Companion
   DX7 bank tab and validate its 8,192-byte BK11+BBS1 image with
   50 DX7 + 10 Bass voices. The FM812 `0x04` physical writer
   requires slot state BLANK or fully validated owned and the
   explicit HOME+SELECT gesture; no forced overwrite of foreign
   contents is supported. Transfer only when the device accepts
   the guarded BEGIN. Finish physical readback, reboot, then
   test original synth 001 Orch.Power, 002 SUMMER II and Bass 1–10.
5. Keep FM811 rollback and original sound backups; *every future
   firmware update may erase the NOR sound-bank regions*. Treat
   restoring the saved sound pack as a separate verified post-update
   phase, not evidence that the updater automatically preserves them.

There has been NO new firmware change or reflash after Sample A
restoration. PR remains draft until A/B/C and DX7+Bass are verified
after reboot on physical FM812.

## OWNER-REPORTED FULL SOUND RECOVERY — 5 November 2026

The owner reports **all audio restored and working** on the physical
FM812 after a firmware flash initially left A/B/C and the DX7 bank
missing/invalid. Restoring Sample A by Companion had already been
independently reported as successful with audible playback. The owner
has now restored B and C as well, selecting **older original saved
sample sets** rather than necessarily the same bytes in the 4-Nov
prelean NOR backup. The owner explicitly confirms **the two previously
replaced DX7 presets 001 and 002 sound and operate correctly**.
Other functionality is reported working, including the broader
DX7/Bass implementation, although there is not a separate recorded
preset-by-preset Bass sweep or precise physical bank SHA for all four
regions yet. Do not invent these test results.

This is a **physical FM812 sound recovery success**, following a
**physical FM812 first-boot NOR retention failure**. We must retain
both facts: the firmware now plays from NOR, but M-UPGRADE should be
treated as potentially erasing custom NOR regions, even for a
geometry-preserving firmware package.

New read-only utility:
```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta123-dx7-nor-only
python3 scripts/beta123_backup_restored_fm812.py --port Felucca
```
It probes only FM-1_812, double-reads active A/B/C and the complete
8KiB DX7 bank, accepts a valid old BK11 or new BK11+BBS1 trailer, and
records the actual count of installed Bass voices. It creates a new
SHA-stamped `~/Documents/FM1 B-Boy/FM812_PostRestore_NOR_Backups/`
archive **without overwriting earlier FM811 backups or sending
any device write**. This new archive is the current musical working
set after choosing the older original samples, and is a better
restoration reference for the next firmware flash.

Before future firmware trials, capture current four-bank snapshots,
preserve FM811 rollback, and plan a *separate guarded post-flash bank
restore* phase. Do not claim automatic NOR retention or automatically
reenable a BBS1 transfer to older FM811.

## VERIFIED PHYSICAL FM812 SOUND SNAPSHOT — 5 November 2026, 15:25 UTC

The owner ran `python3 scripts/beta123_backup_restored_fm812.py --port Felucca`
against the **actual installed FM-1_812**, returning **PASS**. The
read-only client successfully downloaded each A/B/C sample and the
complete shared DX7/Bass NOR bank **twice**, required the two copies of
each file to agree exactly, and validated the full BK11+BBS1 bank.

New independent on-Mac sound recovery point (do not overwrite):

`~/Documents/FM1 B-Boy/FM812_PostRestore_NOR_Backups/FM812_NOR_20261105T152525455016Z/`

| Physical bank | Bytes | SHA-256 of physical double-read backup |
| --- | ---: | --- |
| A.ulaw | 76,800 | `46e92073fa42a1b2851534b64a6a6a2bda8907e939922cfbf3a52b01093ce4cc` |
| B.ulaw | 76,800 | `ec9e2b47fc571a18572e7f3610fb02a998932f63003081fdc692c8dff20af91a` |
| C.ulaw | 76,800 | `eca988e50b53abbcd1864a0ac254fe6f7413c0a4aa855f25e8802296ffa67e14` |
| dx7_bass_bank.bin | 8,192 | `094120696ccf1f4d92ba7e6c1dc21ffa84bfdab00153d0dde2a56051030465f0` |

**Physically confirmed bank contents:** 50 DX7 VMEM voices and **10 Bass
VCED voices** in BK11+BBS1, sharing the original 8KiB DX7 allocation
without additional NOR sectors. The DX7/Bass hash matches the owner-reported
offline initial combined-bank hash in the full Companion. Previous DX7
patches 001 Orch.Power and 002 SUMMER II were separately reported audible
by the owner. The current A/B/C sample hashes differ from the FM811
4-Nov pre-flash archive because the owner intentionally restored the
earlier original sample set.

This upgrades the evidence to **real hardware sound playback plus
complete byte-exact double-read of all four current banks**, and preserves
the prior initial FM812 NOR loss incident. It does NOT by itself prove
every Bass preset was auditioned, persistence across a new power cycle,
or the M-UPGRADE NOR erasure root cause. Do not claim those tests passed
without separate physical confirmation.

**Operational rule:** For each future firmware update, back up all
four physical NOR banks and the firmware first. Treat NOR retention as
unproven and plan a separate guarded restore of the current snapshot.
Keep the older FM811 archive and original rollback unchanged. Store
a duplicate of the new FM812 backup off the Mac before another flash.

## Why Bass needs a slightly different migration

The existing ten Bass presets are **procedural VCED generators**:
`BB65_INIT_VCED[155]` plus ten algorithmic `bb65_patch()` cases.
Unlike the DX7 Lean50 packed voice array, there is no single 10-voice
ROM payload to delete. Replacing Bass requires producing the exact 10
current VCED payloads first, then changing the Bass note-on voice source
to validated NOR. Bass's monophonic sequencer, filters, envelope, FM
engine and note controls must remain identical.

## Shared BK11+BBS1 bank: NO ADDITIONAL NOR SPACE

FM811 uses the physical 8KiB custom DX7 sector allocation
`0xD9000..0xDAFFF` and the verified BK11 50-voice map. Its original
BK11 format requires the final 1,600 bytes to be FF. For FM812 only,
that existing trailer becomes:

| Bank byte position | Length | Content |
| --- | ---: | --- |
| 0..6591 | 6,592 | Unchanged BK11 header, 128-preset mapping and 50 DX7 VMEM voices |
| 6592..6607 | 16 | `BBS1` magic, LE16 version=1, voice count=10, VCED size=155, flags=0, LE32 Bass-voice CRC |
| 6608..8157 | 1,550 | Ten full 155-byte Bass VCED presets (including 10-character names) |
| 8158..8191 | 34 | All FF padding |

The existing BK11 DX7 bank CRC32/SHA-256 and mapping cover bytes
64..6591 and do not change. A separate BBS1 CRC covers the ten Bass
voices. The FM812 C parser accepts a legacy all-FF tail (DX7 works;
**Bass stays silent**) or a fully verified BBS1 tail (both work).
It rejects all other non-FF trailers. FM811's existing bank parser
rejects BBS1 by design — **DO NOT upload BBS1 using FM811**.

FM812 Bass uses an already-validated plain XIP voice copy, never
a raw SPI read or a flash write from the audio callback. The firmware
displays Bass labels from the mounted bank. The old procedural Bass
generator and its INIT VCED are eliminated. This frees application
bytes, not extra user-writable NOR, and must pass real native
JieLi linkage before any physical trial.

## Exact FM811 bank preservation confirmed by owner

The owner completed the read-only double snapshot on 4 November 2026
under `~/Documents/FM1 B-Boy/FM811_PreLean_NOR_Backups/FM811_NOR_20261104T225040644528Z`:

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| A.ulaw | 76,800 | 2696fb8933034962953a8fc309eea8c37f3a6888386c6aa3c1d064c34d4eb53e |
| B.ulaw | 76,800 | 5a31df512f2eb42c872e1b1ff1f56ab0260a9e9bb543a01e9447681453bdd134 |
| C.ulaw | 76,800 | a2f9407af719bd21e7107421b03ff032059803e72bcfd3e473bea6e316db6399 |
| dx7_bank.bin | 8,192 | 1ba92fc8a97a44a0cf1bb29aafeef7f8f01270c4596117ce58c23a6c417b76d3 |

These existing backups need no new readback unless the sounds change.
Retain exact experimental FM811 .fwsc rollback image separately.
NOR data are NOT restored by firmware rollback alone.

## Mac-only source tests + real combined firmware build

From the repository, with changes stashed/committed first:

~~~bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch feature/beta123-dx7-nor-only
git pull --ff-only origin feature/beta123-dx7-nor-only

# Host tests include C-native BK11+BBS1 validation and patch preservation
python3 -m unittest discover -s tests/beta123 -v

# Run the exact existing C Bass generator for ten presets on the Mac
python3 scripts/beta123_extract_bass.py

# Build the COMBINED DX7+Bass FM812 candidate, not the superseded DX7-only one
python3 scripts/beta123_fm812_with_bass.py --package-review-only
python3 scripts/beta123_bass_preflight.py

# Full Companion compatibility check, NO app installation yet
python3 scripts/install_beta123_fm812_companion.py --check
~~~

The new source/firmware output is under
`hardware/ac791n/build/beta123_dx7_bass_nor/`. The source generator
requires the exact pinned hardware-proven FM811 source/app hashes.
The native linker must report RAM headroom above 3 KiB, preserve all
sample/USB/project/boot stages, and recover application flash bytes.
The independent preflight checks the packaged binary, CRCs and OEM
geometry. These scripts do not invoke M-UPGRADE or send any MIDI.

**Do not flash** even if these checks pass without reviewing the report,
retaining recovery images, proving the new complete Companion opens and
planning the explicit Bass-bank migration.

## Prepare the original ten Bass voices + current DX7 bank offline

After source extraction and successful checks, use the saved FM811 DX7
bank as the starting library. This step does NOT touch the device:

~~~bash
BACKUP="$HOME/Documents/FM1 B-Boy/FM811_PreLean_NOR_Backups/FM811_NOR_20261104T225040644528Z"
mkdir -p "$HOME/Documents/FM1 B-Boy/Factory Sound Packs"
python3 scripts/beta123_prepare_initial_bass_bank.py \
  --dx7-backup "$BACKUP/dx7_bank.bin" \
  --out "$HOME/Documents/FM1 B-Boy/Factory Sound Packs/FM812_Combined_Original_Bass.bin"
~~~

The resulting exact 8,192-byte BBS1 image preserves Orch.Power and
SUMMER II in the current DX7 bank and adds the exact ten generated Bass
voices. The metadata file records hashes and the no-new-sectors contract.

A verified A/B/C + DX7+Bass sound-pack archive can then be built:

~~~bash
python3 scripts/beta123_factory_soundpack.py --build \
  --a "$BACKUP/A.ulaw" --b "$BACKUP/B.ulaw" --c "$BACKUP/C.ulaw" \
  --dx7 "$HOME/Documents/FM1 B-Boy/Factory Sound Packs/FM812_Combined_Original_Bass.bin"
~~~

The output is a NONFLASHABLE sound-pack ZIP. It is not bundled inside
the firmware application. No unattended NOR writes are implemented.

## Physical test sequence — NOT AUTHORIZED YET

Only after separate FM812 image and Companion checks:

1. Verify working FM811 and the saved four-bank snapshot remain intact.
2. Install a separately signed full FM812 Companion clone (retains working
   FM811 Companion). This switches strict transfer identity gating to FM812.
3. Owner-directed M-UPGRADE of independently approved FM812 candidate,
   with the full known-good FM811 rollback package available.
4. Boot on FM812. A valid legacy DX7-only bank should play DX7; Bass
   reports NO BASS and is silent until combined BBS1 installed.
5. Select the prepared combined bank in the new Companion, perform
   owner-authorised 0x04 transfer with HOME+SELECT and readback. Reboot.
6. Verify all 50 DX7 voices, Bass 1..10, A/B/C, Save/Load, sequencer,
   mixer and effects. Repeat a Bass .syx single-voice edit and confirm
   original DX7 and nine other Bass sounds remain untouched.
7. Back up the new full bank; only then consider keeping FM812 as the
   new working checkpoint.

The DX7 + Bass bank still uses `0xD9000..0xDAFFF`, overlapping
stock Sloop USR3; manufacturer compatibility/updater NOR preservation
remain unproven. Interruption of single-copy NOR writes can temporarily
lose the bank. No extra sectors are allocated or assumed owned.

## Files

- `scripts/beta123_extract_bass.py` — pinned host C extraction of ten Bass VCED voices.
- `companion/bboy_beta123_bass_bank.py` — V1/V2 reader, 10-voice slot editor, offline .syx import, provenance.
- `scripts/beta123_prepare_initial_bass_bank.py` — bootstraps BBS1 from the FM811 DX7 snapshot and native Bass seed.
- `scripts/beta123_fm812_with_bass.py` — source-pinned FM812 C bank parser/reader, native link and review packaging.
- `scripts/beta123_bass_preflight.py` — independent packaged firmware integrity/geometry audit.
- `companion/bboy_beta123_wire.py` — legacy 0x04 frame codec plus FM812-only BBS1 inspector.
- `companion/bboy_beta123_bass_ui.py` — Bass selection in existing full Bank Transfer.
- `scripts/install_beta123_fm812_companion.py` — safe complete-app clone and copy/identity gates.
- `scripts/beta123_factory_soundpack.py` — offline A/B/C + DX7 + Bass ZIP archive.
- `tests/beta123/` — Python and native C host-only tests.
