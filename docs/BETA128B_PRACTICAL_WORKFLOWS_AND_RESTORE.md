# Beta 1.2.8B — concise workflows, fewer tabs, verified Restore Sounds

**11 November 2026.** User direction: retain the dusty crate-digger/
underground hip-hop visual identity, **remove promotional slogans**,
minimise main tabs and make ordinary file actions predictable:
**Edit, Load, Save, Send, Restore**. Keep FM816, existing receipts,
original 1.2.7 and 1.2.8A installs intact.

## Implemented in this release candidate

This is a new, full separate installation:

\`~/Applications/B-Boy Companion Beta 1.2.8B FM816.app\`

The new \`bboy_beta128b_crate.CrateHome\` offers six practical task
groups, with concise descriptions and explicit actions:
- Samples A/B/C → **Edit samples** (the original waveform editor) or
  **Send/replace** (the existing physical three-slot transfer controls).
- Drums → **Replace a drum** (existing proven Pad/WAV/Send) or
  **Save last verified kit** (new \`.bbdk\`, from the latest local
  verified receipt, never falsely described as a fresh device read).
- DX7 + Bass → the existing 50-voice/10-bass bank UI; or Restore.
- Projects → existing Save FM-1 song to Mac, Open desktop project and
  Send back to FM-1 controls.
- Record → original audio input/loop workflow.
- Restore Sounds → the new four-bank verified recovery panel.

The Crate retains its asphalt/cream/orange/oxidised-green theme,
but deletes the DIG/CHOP/FLIP/REPEAT slogan, “Your beats...” sentence
and decorative category taglines. Buttons use direct task labels.

**Fewer tabs by default:** Home, Samples, Transfers, Projects.
Original Drum Kit, Recorder, USB, Sample Storage, firmware installer
and historical tools remain present, but are tucked away and opened
only through Home navigation. Opening a task reuses exactly the
original panel instance, not a second transfer widget or a duplicate
MIDI writer. Advanced / Legacy still loads the old experimental Crate
only on deliberate request.

## RESTORE SOUNDS — one folder, two existing guarded senders

\`bboy_beta128b_recovery.RecoveryPanel\` can load one **physically
double-read verified** A/B/C + DX7/Bass snapshot folder (such as the
already preserved FM812 pretrial archive):
- checks the archive's original \`manifest.json\`, all four bank
  SHA-256/lengths and the legacy BK11+BBS1 combined DX7/10-Bass parser;
- **Restore Samples A+B+C** passes the verified folder into the
  existing \`BankTransferTab.restore_abc_batch_archive()\` and
  displays its original confirm/typed safety gate; each of three slots
  has its own physical HOME+SELECT and full NOR readback;
- **Restore DX7+Bass** loads the same archive's 8KiB bank into the
  existing \`BankTransferTab.send_dx7()\` with the original physical
  backup/CRC/readback and confirmed write;
- **Export last verified drum kit** saves a NEW \`.bbdk\` from the
  current *local receipt* (no device access, no overwritten kit).
  This is not an automatic complete NOR drum snapshot or a physical
  restore and must not be described as one.

No sender is called by choosing a snapshot folder; pressing one of the
specific restore actions is mandatory. This release **does not** start
an automatic multi-bank writer, create a live full four-bank backup,
overwrite sound files or flash firmware.

**Important:** Restoring user drums after reflashing a *different*
firmware requires a separate flash-layout and CRC-neutrality check.
The four-bank backup/restore does not include the BBD1 drum bank.
The next feature should be one-click **Back up my sounds** covering
actual current A/B/C + DX7/Bass and latest drum receipt, with explicit
date/firmware identity, followed by a compatibility-gated restore
wizard. Until that exists, preserve the validated four-bank snapshot
and original physical pad receipts separately and do not advertise a
universal restore operation. Projects are also separate from these
NOR sound banks: use Project Save to Mac.

The existing FM816 manufacturer-app-tail write remains non-atomic
on power loss. A successful transfer does not prove recovery after
corrupt app JLFS checksums.

## Delivery boundary and tests

New files:
- \`companion/bboy_beta128b_crate.py\`
- \`companion/bboy_beta128b_recovery.py\`
- \`scripts/install_beta128b_practical_companion.py\`
- \`tests/beta124/test_beta128b_practical_companion.py\`

The installer clones the COMPLETE installed 1.2.8A app, changes
ONLY the CrateHome import plus one extra \`companion=self\` argument
so the new page can call the original existing BankTransferTab,
and adds the two UI-only modules. The SHA-checked verification
compares all other *original runtime files byte-for-byte*. Installer
never overwrites an existing app or opens a device port.

**151/151 host regression tests PASS** on GitHub Actions run
\`42930330840\`; none is a proof of Mac native GUI layout, so the
owner should check the new app before using physical transfers.

## Mac preflight/install — no firmware/USB/NOR operation

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v

python3 scripts/install_beta128b_practical_companion.py --check
python3 scripts/install_beta128b_practical_companion.py --install
python3 scripts/install_beta128b_practical_companion.py --check

open "$HOME/Applications/B-Boy Companion Beta 1.2.8B FM816.app"
\`\`\`

Check Home, Samples, Transfers → Drums, Transfers → DX7+Bass,
Projects, Record, Restore Sounds, Device / USB, Storage, Firmware
Tools and optional Advanced/Legacy. On first visual inspection,
**do not press Send or Restore**; choose the verified archive folder
for OFFLINE validation only. The old full 1.2.8A and 1.2.7 apps
remain available if any navigation is unsatisfactory.

## Follow-on work

1. Validate native Mac top-nav hide/unhide and Crate shortcuts.
2. Add one-button **Read & Back Up All Current Sounds**, physical
   read-only double-verified A/B/C + DX7/Bass plus the latest drum kit,
   with no legacy firmware assumptions and consistent restore manifest.
3. Add a compatibility-gated post-firmware-update restore wizard,
   including sequential, prior-state-aware drum replacements only
   when physical firmware identity and bank geometry permit.
4. Merge the remaining editor/load/export controls into each primary
   workflow and remove inaccurate old FM811/FM812 captions AFTER
   checking actual FM816 behavior.
5. Final visual pass, then separate hardware LCD styling later.

