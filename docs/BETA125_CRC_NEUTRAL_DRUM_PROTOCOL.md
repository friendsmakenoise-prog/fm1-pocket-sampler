# Beta 1.2.5 / next firmware — CRC-neutral individual drum swap research

**7 November 2026. Current hardware: FM-1_814, static custom Kick01 and all A/B/C + DX7/Bass restored, owner-confirmed. Working firmware and full Beta 1.2.5 Companion are NOT modified by this research.**

## What was actually discovered

The working FM814 has BBD1 at physical NOR \`0x5A000..0x91FFF\`, within
the fixed, encrypted JLFS \`app.bin\` \`0x4120..0x920DB\`. The app descriptor
and its parent app_area contain CRC16 checksums (same CCITT-style
\`binascii.crc_hqx(...,0)\` algorithm). Until now we assumed changing a pad
would necessarily require rewriting both boot-critical JLFS headers.

It is possible to change BBD1 *and* preserve the existing app.bin CRC16
by introducing compensating bytes INSIDE BBD1. Because app_area contains
the same fixed-length app interval with the same prefix/suffix, holding
the app's CRC16 constant also holds app_area CRC16 constant. The remainder
of app.bin, boot, CFG, VM, A/B/C, projects, and DX7+Bass do not change.

The new **BN25** prototype uses bytes 32–35 of only the SECOND BBD1
4KiB metadata sector as a four-byte free nonce. Each of the two metadata
sectors has a separately recomputed header CRC32 at bytes 28–31; both
carry the same BN25 marker at bytes 36–39 and otherwise have identical
metadata and all 16 voice records. The original BBD1 format with two
identical headers remains accepted by the extended read-only C parser.

The host computes a 32-to-16-bit linear map (CRC32 update followed by
app CRC16) and solves its GF(2) system for the nonce. No brute-force
over the complete 1 MiB flash is needed. It then independently checks:
the target drum is the ONLY changed audio voice; 15 voices preserve
byte-exact audio and metadata; the BBD1 image retains valid pad CRC32s,
rates, mapping, bounds and FF padding; both header CRC32s validate;
the original and patched \`app.bin\` CRC16 values are identical; and
the original and patched *full app_area* CRC16 values are identical.

This is a proof of a *final-state CRC property*, not proof that
in-place flash writes are safe. Raw AC791N app flash is encrypted,
while CPU XIP is decrypted, so a physical writer would require
exact per-address ciphertext conversion, RAM-resident erase/program,
XIP/interrupt discipline, watchdog feeding, physical HOME+SELECT
approval, read-before-write backup and complete NOR readback.
None of those write capabilities has been added.

## Code already committed to the EXISTING feature branch

- \`scripts/beta125_crc_neutral_drum.py\`: deterministic exact-FM814
  offline one-pad CRC-neutral app transformer and optional report/BBD1
  review fixture; refuses all non-pinned firmware, changed other drums,
  altered geometry or mismatched JLFS.
- \`hardware/ac791n/project/beta124_drum_image.c\`: read-only, bounded
  C validator extended to accept *either* classic duplicate BBD1 headers
  or BN25 dual metadata with independent CRC32 and only the four-byte
  nonce plus CRC32 differing; every other validation remains strict.
  This change is SOURCE ONLY until a new identity is compiled and flashed.
- \`tests/beta124/test_beta125_crc_neutral.py\`: Python and **native
  host-compiled C** parity, three different pad keys, untouched audio,
  exact CRC16 at both nesting levels, tampered metadata, corrupted
  audio and single-voice enforcement.

GitHub Actions \`42421081234\` PASSED on 7 November 2026
(commit \`de5374aa\`), including the new native C tests. This is OFFLINE
CI, not a Mac JieLi link or a physical flash/write test.

## Read-only Mac checkpoint

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v
\`\`\`

To prove neutralization against the **actual pinned FM814 FWSC**, use
the complete Companion's existing 16-drum editor to produce a NEW
\`.bbdk\` with **exactly one voice changed relative to the static FM814
custom-kick kit**. Do not point the tool at the SAME original Kick kit;
the fail-closed tool intentionally rejects no-op updates. E.g.:

\`\`\`bash
python3 scripts/beta125_crc_neutral_drum.py \
  --firmware "hardware/ac791n/build/beta124_fm814_manual_trial/FM814_Custom_Kick_MANUAL_TRIAL.fwsc" \
  --kit "$HOME/Documents/FM1 B-Boy/Drum Kits/<NEW_ONE_PAD_EDITED_KIT>.bbdk" \
  --key 1
\`\`\`

Replace the placeholder with the actual new file and select the
physical drum key that was edited. This command is local and read-only
when \`--out-report\` and \`--out-image\` are omitted. Optional output
paths must be **new** files; generated \`.bbd1\` is a HOST-ONLY
review fixture, *not* an upload or firmware file.

Success must explicitly say \`PASS BETA125 JLFS-CRC-NEUTRAL ONE-PAD OFFLINE PROOF\`.
Expected report: \`crc16_unchanged=true\`,
\`original_app_area_crc16 == candidate_app_area_crc16\`, all
15 non-target voices byte exact; non-target NOR wholly unchanged.
If any source SHA, identity, signature, metadata or size fails: STOP.

## Very important physical caveats

1. **The installed FM814 does NOT support BN25.** Its drum reader
   requires identical metadata copies. The repository's updated C
   parser must be compiled into a **new, independently checked**
   firmware identity *before* any BN25 data is useful on the device.
2. **No live write protocol exists yet.** There is no USB opcode,
   NOR bank writer or Companion Send button for drums. A host-only
   CRC-neutral candidate is NOT directly flashable.
3. **Power-cut safety is NOT solved.** During a 4KiB sector erase or
   sequential multi-sector update, intermediate bytes can invalidate
   JLFS CRC and break boot. A successful final-state CRC is not an
   atomic flash transaction. A rollback FWSC file is not, by itself,
   proof of bootloader recovery if the application cannot start.
4. **XIP execution and encryption are NOT solved.** The current
   read-only bridge never erases app flash and must not be repurposed
   into an in-place writer without native/JieLi and real-hardware
   validation of RAM execution, interrupts, watchdog and flash state.
5. The manufacturer M-UPGRADE has already wiped/invalidated all four
   independent sound banks. The verified four-bank restore and the
   working Beta 1.2.5 Companion remain protected rollback assets.

## Specific engineering steps remaining

1. Use the exact FM814 FWSC and a new one-pad kit to run the proof on
   real link/firmware bytes; independently reconfirm both JLFS CRC16s.
2. Produce a review-only new firmware identity with the BN25
   *read-only* parser, link on the actual Mac JieLi toolchain, audit
   free RAM/code gap and all ROM fallback audio.
3. Establish a bootloader-level recovery route from a deliberately
   invalid app CRC **before** enabling live app-area writes.
4. Build a separate, physically gated 0x05 (proposed, NOT allocated)
   drum protocol, with per-sector plaintext/ciphertext translation,
   sector backups, offline/physical validation and full readback.
   No existing 0x02/0x03/0x04 or OTA opcodes may be repurposed.
5. Only then implement a guarded new full Companion transfer button
   and trial one pad. Do not redesign the Companion or overwrite
   installed FM814.

**Bottom line:** the final-state JLFS CRC obstacle now has a
concrete solution backed by executable tests. Boot recovery and safe
in-place XIP writes are still genuine blockers. Do not use this
as permission to flash or physically rewrite FM814.

## FM815 read-only bridge preparation is now implemented (no flash)

\`scripts/beta125_fm815_readonly_neutral_bridge.py\` generates
a SEPARATE native source and MAC JieLi build location under
\`hardware/ac791n/build/beta125_fm815_bn25_readonly/\`.
It inherits the exact SHA-pinned FM812 source, all existing A/B/C,
DX7+Bass, project and 16 drum functionality, and includes the new
BN25-aware read-only C parser in the original boot-time bridge.

- \`--source-only\`: verifies immutable parent source, native source
  transform and exact staged Bass/DX7 validator, without compiling.
- \`--link-review\`: builds with the **actual JieLi Mac linker**, requires
  the retained ROM fallback and identity markers, an app of at most
  343,776 bytes and >=3,072 bytes remaining RAM.
- \`--package-review-only --kit ...\`: takes the **same original custom
  Kick01 BBD1** SHA as proven on FM814, independently packages against
  the original reviewed FM812 FWSC and changes only two linked 8-byte
  identity strings from FM-1_813 to distinct FM-1_815 (two changed
  bytes), plus JLFS and UFW CRCs. Checks untouched boot/CFG/VM, fixed
  app layout, static bank, preserved original ROMs, encryption
  roundtrip, and all unchanged non-flash UFW members.

**These modes never open MIDI or write NOR. The FM815 output is a
separate, review-only build artifact, not approved for flashing.**

Exact next Mac commands (STOP and report output on any failure):

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v

python3 scripts/beta125_fm815_readonly_neutral_bridge.py --source-only
python3 scripts/beta125_fm815_readonly_neutral_bridge.py --link-review
\`\`\`

If native linking passes, the *optional* static same-kick
firmware review package can then be generated without device access:

\`\`\`bash
python3 scripts/beta125_fm815_readonly_neutral_bridge.py \
  --package-review-only \
  --kit "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_Drums_Pad01_Edited.bbdk"
\`\`\`

At this stage physical FM814 remains the working reference and does not
receive an app update. A separate FM815 manual trial would later require
the same fully reviewed four-bank restoration, explicit user approval
and bootloader recovery verification. Neither a successful Mac link nor
a successful CRC-neutral candidate proves physical power-cut safety.



## Owner Mac native FM815 link PASS — 7 November 2026

The owner pulled commit \`9609a4d\` and ran the actual Mac JieLi
\`--source-only\` and \`--link-review\` gates. All **86/86**
Beta124/Beta125 tests passed on the Mac. The FM815 native link then
returned:

- **PASS: NATIVE JIELI LINK PASS; NOT FLASH APPROVED**
- Native application **340,288 bytes** (FM813 was 340,128)
- **3,696 bytes free RAM** (minimum 3,072)
- **11,680 bytes code-to-bank gap** (minimum 8,192)
- Eight non-fatal compiler warnings, involving inherited unused
  declarations and C initializer braces

No FM815 firmware was packaged or flashed in this test, and the
working FM814 and restored four banks are untouched.

### Newly committed independent FM815 review (90/90 CI tests)

\`scripts/beta125_fm815_independent_preflight.py\` is a separately
implemented, **read-only** full package audit. It authenticates the
same original owner-installed FM814 trial FWSC; independently decodes
FM814/FM815 UFW + encrypted NOR flash and JLFS, verifies both app
CRCs, the exact actual JieLi linked program plus FM815 identities,
all 16 original ROM fallback samples, unchanged hardware-tested
static custom Kick01 BBD1 checksum, code/RAM margins and the absence
of changes to boot, CFG, VM, A/B/C, DX7/Bass or other protected members.
It also verifies \`BN25\` C source and generated-source SHA. Its
companion tests exercise a **full synthetic FWSC**, including original
drum sample arrays, and refusal of tampered firmware, link, bank,
permission/manifest or memory limits.

**GitHub Actions PASS 90/90**, run \`42423110128\`,
commit \`7f6d285d\`. This is CI only; the actual FM815
review-only package still needs to be generated on the Mac.

Now the **next Mac-only step** is:

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v

python3 scripts/beta125_fm815_readonly_neutral_bridge.py \
  --package-review-only \
  --kit "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_Drums_Pad01_Edited.bbdk"

python3 scripts/beta125_fm815_independent_preflight.py
\`\`\`

**STOP on any error.** The kit must be the original existing
single custom Kick01 kit used for the FM814 build, byte-exact. The
packager re-links using the JieLi Mac toolchain, pins the exact existing
bank SHA and emits a new \`REVIEW_ONLY_DO_NOT_FLASH.fwsc\` within
\`hardware/ac791n/build/beta125_fm815_bn25_readonly/\`. The independent
preflight is a separate check and may only PASS if the new FWSC,
live native output, source and original FM814 trial package agree.

A passing preflight would establish **off-device firmware package
integrity**, NOT live drum uploads, NOR writer safety, power-loss
atomicity, bootloader recovery, or physical FM815 functionality.
Do not use M-UPGRADE on this review-only candidate.


## Owner independent FM815 FWSC preflight PASS — 7 November 2026

The owner completed exact native re-link, review-only UFW/JLFS packaging
and the SEPARATE independent preflight. Both passed.

- Original physical FM814 SHA256:
  \`33df635e4c71dd8a661a7522165d9541a8081edd08abe0fe042abbfc55c3fad7\`
- Actual FM815 review-only FWSC SHA256:
  \`cfcb7d220af85241955b3ff475ecadbe1848c2e7b40c6075dc6275e2f2f968bd\`
- Unchanged custom-Kick BBD1 SHA256:
  \`93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db\`
- Actual AC791N linked app: 340,288 bytes; 3,696 bytes free RAM;
  11,680 bytes application-to-bank gap.
- All 16 native ROM fallbacks, vendor boot/CFG/VM, A/B/C, DX7/Bass,
  UFW auxiliary members and geometry independently preserved.

### Next implemented step: actual-FWSC in-memory one-pad trial

The new
\`scripts/beta125_fm815_real_fwsc_pad_rehearsal.py\`
requires the exact SHA-pinned FM815 and FM814 FWSC files, reruns the
independent package auditor and then *only in Python memory*:

1. Reconstructs all 16 real drums from the FM815 BBD1 bytes.
2. Changes exactly ONE u-law byte of a selected voice (not a useful
   replacement sample, not saved to disk).
3. Solves the BN25 32-bit nonce to retain BOTH original JLFS CRC16s.
4. Validates 16 drums, audio CRC32s, 15 unchanged voices and two
   independent BN25 metadata CRC32s.
5. Encrypts full source/target flash with the pinned JieLi algorithm,
   checks raw physical 4KiB sectors and zero-to-one flash transitions
   which would require erasure.
6. Models all orderings of completely changed 4KiB sector writes and
   counts intermediate states with invalid boot CRC.

The final CRC-neutral app may be valid while intermediate update states
remain **invalid**. This is evidence of a power-loss risk, NOT evidence
of bootloader recovery. Page-program interruption, RAM-resident SPI
flash code, watchdog, interrupts, block encryption while writing, exact
XIP rules and M-UPGRADE bootloader recovery remain unproven.

Host CI now **95/95 passed**, run \`42423814137\` (commit
\`da67ca47\`), including three sequential BN25 substitutions from a
validated prior BN25 image. A previous limitation that only accepted
the first legacy-BBD1-to-BN25 transition is fixed in the offline
transformer, with a malformed-prior-metadata rejection test.

**Owner's next read-only Mac command:**

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v
python3 scripts/beta125_fm815_real_fwsc_pad_rehearsal.py --key 2
\`\`\`

Expect \`PASS FM815 REAL FWSC OFFLINE CRC-NEUTRAL PAD REHEARSAL\`
and a JSON report containing the list of physically affected NOR
4KiB sectors and count of invalid intermediate CRC states.
**Do not flash the FM815 review-only image or write any BBD1 sector.**
Successful offline results are engineering input, not a greenlight
for live USB hot swapping.
