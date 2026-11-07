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

