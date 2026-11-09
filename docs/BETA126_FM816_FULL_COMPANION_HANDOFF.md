# FM816 Beta 1.2.6 — COMPLETE Companion integration checkpoint

**8 November 2026.** Owner Mac independently verified the real
FM-1_816 review-only FWSC. This is a documented **offline** firmware
integrity milestone, not a physical drum-transfer proof.

- Working owner-installed FM814 FWSC SHA256:
  \`33df635e4c71dd8a661a7522165d9541a8081edd08abe0fe042abbfc55c3fad7\`
- Independently verified new FM816 review-only FWSC SHA256:
  \`059ed626b03004e5e3bef67d9cfa5c3f4c9f99655b1e28cd7607c0f29a5cf840\`
- Exact existing FM814 custom Kick01 BBD1:
  \`93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db\`
- JieLi linked native application: **345,424 bytes**;
  **3,504 bytes free RAM**; **6,544 bytes gap before BBD1**.
- Both native link and independent full UFW/JLFS/ROM preflight PASS.
  Original 16 ROM fallback drums, all protected NOR regions, original
  A/B/C, 50 DX7 + 10 Bass, projects and eight UFW members retained.
- **NO USB, MIDI, NOR writes, manufacturer M-UPGRADE or flash
  approval**. FM814 remains on the physical unit.

## New full Companion, NOT a separate experimental app

The existing complete **Beta 1.2.5 FM814 ABC Batch Restore.app** is
the exact pinned SOURCE. The new independent clone will be named
**B-Boy Companion Beta 1.2.6 FM816 Drum Transfer Lab.app**.
It retains every existing tab (A/B/C, 16-Drum, Record Input, storage,
Projects/Sync, USB, Build/Install, Bank Transfer), existing wave editor,
sample batch restore and DX7+Bass transfers. It redirects exactly ONE
Drum tab import to \`bboy_beta126_drum_ui\`, which calls
\`bboy_beta124_drum_ui.attach()\` then adds the FM816 transfer section.
No app redesign, original files replaced in place, or separate process.

New modules:
- \`companion/bboy_beta126_drum_plan.py\` — exact SHA-pinned real FM816
  firmware source, complete original custom-Kick BBD1 validation, and
  one selected physical pad's CRC-neutral encrypted 4KiB sector plan.
  Also supports an independently read-back-verified *previous* transfer
  receipt as the basis for 2nd/3rd sequential pad replacements. If
  unrelated pads would change it REFUSES before opening MIDI.
- \`companion/bboy_beta126_drum_ui.py\` — unchanged original drum editor,
  buttons to choose the reviewed FM816 firmware, prepared .bbdk kit,
  optional previous verified transfer receipt folder, preview offline,
  and transfer exactly ONE selected physical pad. Requires a matching
  preview, user-visible boot-risk warning, exact typed
  \`I ACCEPT FM816 APP FLASH RISK\`, live FM816 identity, physical
  HOME+SELECT and original Bank Transfer's job/confirmation callbacks.
- \`companion/bboy_beta126_drum_wire.py\` + \`beta126_drum_swap.py\` —
  0x05 transfer codec, fully verified source+destination physical
  4KiB sectors, double device readback before first erase,
  per-sector old/new CRC32, 32-byte in-RAM flash programs, full
  per-sector readback and independent final raw-NOR verification.
  Copies old full BBD1 and each raw affected sector to Mac BEFORE BEGIN,
  and saves a new receipt after successful physical post-VERIFY.
- Existing \`beta125_crc_neutral_drum.py\`, \`stageaz_fwsc.py\`,
  \`stagebe_package.py\`, \`stagebe_build.py\` are copied into the
  cloned runtime as pinned, verified Python dependencies. The
  original Beta 1.2.5 app remains byte-exact and intact.

CI host-run at \`eb0f6c0\` reports **117/117 tests PASS**,
including an actual temporary full-Companion clone and byte-exact
parent preservation; real synthetic UFW first+second FM816 one-pad
transitions; prior-receipt and stale-source rejection; and the
original full bank restore/drum-editor tests. This is **not** evidence
of native Mac GUI execution or physical NOR writes.

## Next Mac check and INSTALL — still no device access

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v

python3 scripts/install_beta126_fm816_full_companion.py --check
python3 scripts/install_beta126_fm816_full_companion.py --install
python3 scripts/install_beta126_fm816_full_companion.py --check
\`\`\`

This does not flash firmware, open MIDI, run M-UPGRADE or write NOR.
If installer STOPs or destination already exists, do NOT overwrite it.
After install open:

\`\`\`bash
open "$HOME/Applications/B-Boy Companion Beta 1.2.6 FM816 Drum Transfer Lab.app"
\`\`\`

In **Bank Transfer → 16 Drum Kit**, scroll down to
**FM816 · One-pad USB drum transfer (experimental)**.
For the FIRST offline preview select the exact
\`BBOY_Beta126_FM-1_816_DRUM_WRITER_REVIEW_ONLY_DO_NOT_FLASH.fwsc\`
and a NEW prepared one-pad .bbdk made from the original custom-Kick01
kit. Leave the prior receipt blank. Select the corresponding physical
key in the existing drum editor and click **Preview ONE pad transfer
(offline; no MIDI)**. DO NOT CLICK TRANSFER and do not flash the
review-only FWSC at this stage.

A subsequent pad change requires a verified receipt directory created
by the previous physical FM816 transfer. Current pre-erase sector
double reads catch stale/mismatched client sources before writing.

### Before first actual hardware trial

1. Check the new Companion GUI opens and all previous tab panels work.
2. Review the exact FM816 experimental firmware candidate and source
   independently. Even an owner-accepted power-cut risk does not prove
   bootloader recovery or actual AC791N running-XIP erase safety.
3. Only with explicit per-trial confirmation, install exactly that
   firmware through the established owner-operated firmware updater;
   expect existing four user sound banks may require restoration.
4. Confirm FM816 device identity and normal playback BEFORE any 0x05
   write. First transfer should be only one specifically selected pad.
5. Keep the Mac/USB and instrument powered continuously during the
   complete multi-sector update, then independently verify old+new
   byte receipts and reboot/playback. Hardware might still fail;
   a rollback FWSC is not equivalent to proven recovery from invalid
   app CRC.

Full-chip backup was deferred at owner request; it is not required
by the new Mac installer, but this means physical recovery from an
interrupted app-tail write remains unverified. Preserve FM814 rollback
and the physically verified A/B/C + DX7/Bass archives.


## 9 November 2026 — Beta 1.2.6 installer STOP fixed (no earlier apps needed)

Actual owner Mac: \`python3 -m unittest discover -s tests/beta124 -v\`
**117/117 PASS**, but \`--check\` and \`--install\` both returned
\`STOP complete FM814 ABC batch Companion: original installed FM814
full Companion is missing\`.

**Root cause:** new Beta 1.2.6 installer incorrectly called
\`install_beta124_fm814_abc_batch_companion.inspect(previous.SOURCE, src)\`.
That previous-generation inspector requires the old standalone
\`B-Boy Companion Beta 1.2.4 FM814 Drum Bridge.app\`, which the owner
no longer needs to retain after Beta 1.2.5 was installed and tested.
The existing complete Beta 1.2.5 source app is valid in its own right;
requiring all ancestral .app bundles was an installer bug.

**Fix:** \`scripts/install_beta126_fm816_full_companion.py\` now
validates the installed COMPLETE Beta 1.2.5 directly by:
- exact bundle-ID lineage suffix \`fm813->fm814->abc-batch125\`;
- correct installed app display identity, native launcher and runtime;
- all original Companion modules, complete main tab marker;
- byte-exact vetted A+B+C batch helper from GitHub source;
- preserved Bank Transfer ABC, DX7+Bass, original 16-drum editor,
  physical chord callback and three-slot restore method.

This also fixes a previously overlooked FM816 usability gap:
Beta 1.2.5's old A/B/C and DX7 transport client identities were
FM-1_814-only. The new cloned FM816 app now retargets EXACT
\`FM-1_814\` identity literals to \`FM-1_816\` in
\`beta100_sample_swap.py\`, \`beta101_recovery.py\`,
\`beta110_dx7_swap.py\` and the Bank Transfer tab.
The original installed Beta 1.2.5 files remain untouched and keep
their FM814 identity gates.

A real full-app synthetic test deletes the older FM813/FM814 app
directories and proves Beta 1.2.6 can still be inspected, cloned,
read back and verified from the complete Beta 1.2.5 alone, with
original source module bytes unchanged.
**117/117 GitHub CI PASS** at commit \`a9516b5d39a8\`
(run \`42708284860\`).

### Owner retry — Mac application cloning only

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap

python3 scripts/install_beta126_fm816_full_companion.py --check
python3 scripts/install_beta126_fm816_full_companion.py --install
python3 scripts/install_beta126_fm816_full_companion.py --check
\`\`\`

After all PASS:

\`\`\`bash
open "$HOME/Applications/B-Boy Companion Beta 1.2.6 FM816 Drum Transfer Lab.app"
\`\`\`

Inspect the original 16 Drum Kit page and new FM816 panel; only
use OFFLINE PREVIEW before physical FWSC installation. DO NOT
click \`TRANSFER\`, and DO NOT FLASH FM816 review-only firmware
based on an offline installer result. Power-cut and running-XIP
NOR write safety remain hardware-unproven.


## 9 November 2026 — physical pad 02 SNARE offline GUI preview PASS

Owner opened the full Beta 1.2.6 Companion and used the EXISTING
16-drum editor to make
\`~/Documents/FM1 B-Boy/Drum Kits/FM812_Drums_Pad02_Edited.bbdk\`
from original \`FM812_Drums_Pad01_Edited.bbdk\` with WAV
\`Wdd_Snr.wav\`.

The reviewed FM816 \`.fwsc\` was selected from
\`hardware/ac791n/build/beta126_fm816_live_drum_review/\` and the
new **Preview ONE pad transfer (offline; no MIDI)** showed:

> OFFLINE PASS: physical pad 02, 4 guarded 4KiB sectors
> (0x6b000, 0x6c000, 0x5a000, 0x5b000).
> Previous bank CRC+15 other pads preserved; NO MIDI used.
> Risk: interrupted firmware-area write may prevent boot.

Physical FM-1 still runs FM814. The preview NEVER writes flash.

### New cross-language USB parity and trial-bundle preparation

Added host-compiled Python-to-C end-to-end 0x05 frame tests
(\`tests/beta124/beta126_python_c_wire_bridge.c\` and
\`test_beta126_cross_language_wire.py\`).
The **actual Companion Python packet encoder** sends CAPS, raw sector
READ, BEGIN/ABORT and malformed requests into the **production C
receiver and reply packer**, including 79-byte full SysEx 32-byte raw
read replies. This matches the established 79-byte A/B/C readback
reply length in \`stagebg_wire.c\`; device USB runtime is still
unverified until actual hardware.

Also added
\`scripts/beta126_fm816_prepare_manual_trial.py\`.
It strictly checks exact FWSC SHA
\`059ed626b03004e5e3bef67d9cfa5c3f4c9f99655b1e28cd7607c0f29a5cf840\`,
known-good FM814 SHA
\`33df635e4c71dd8a661a7522165d9541a8081edd08abe0fe042abbfc55c3fad7\`,
independent FWSC/UFW/JLFS integrity, actual installed COMPLETE Beta
1.2.6 Companion, already verified previous FM814 manual trial, four
physically backed up sound-bank files and the owner's one-pad snare
plan. It creates a NEW ignored build directory containing:
- bit-identical FM816 trial **candidate** FWSC (never approved just
  because it was copied);
- exact owner-working FM814 firmware rollback and earlier FM812 FWSC;
- original custom Kick kit and new snare edit;
- the four exact archived A/B/C and DX7+Bass files and manifest;
- local SHA manifest and explicit app-write recovery-risk note.

**126/126 host tests PASS**, GitHub Actions run
\`42711310156\` at commit \`4974c444eebae3d1a4d7f037d64e3e17e0e45aa7\`.
There is NO firmware upload or USB activity in these tools.

Next Mac CHECK/PREPARE/VERIFY, not flash:

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v

python3 scripts/beta126_fm816_prepare_manual_trial.py --check
python3 scripts/beta126_fm816_prepare_manual_trial.py --prepare
python3 scripts/beta126_fm816_prepare_manual_trial.py --verify
\`\`\`

Output directory:
\`hardware/ac791n/build/beta126_fm816_manual_trial/\`.
No flashing approval, M-UPGRADE, MIDI or NOR writes are given. If
anything STOPs, inspect the exact owner Mac result; no protection
gates should be bypassed. A successful staged candidate is NOT
physical writer proof, and full-chip ROM recovery is still unavailable
on the owner's presently running FM814. Separate exact-image owner
approval and a controlled hardware FM816 boot check are required
before ever pressing TRANSFER.
