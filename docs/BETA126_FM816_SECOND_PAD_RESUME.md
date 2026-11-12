# FM816: Resume drum editing from the FIRST successful physical receipt

**10 November 2026.** Owner confirmed physical Pad02 SNARE replacement
with \`Wdd_Snr.wav\` in the existing complete Beta1.2.6 Companion,
followed by successful persistence. Screenshot shows a physical PASS,
a local \`Pad02_...Z\` receipt folder, verified changed raw sectors
\`[17,18,0,1]\`, and a new bank SHA-256. We do not guess that any
other pad has been physically rewritten.

### Why this matters for the SECOND physical drum edit

The source selector in the original offline 16-drum editor still
points at \`FM812_Drums_Pad01_Edited.bbdk\`, created before Pad02
replacement. If the next edit starts from that old kit, it is stale
relative to the actual BN25 bank in the running FM816. Host
\`make_crc_neutral\` is designed to REFUSE that mismatch; do not
bypass it or copy the original kit over the new drum sounds.

The original complete Beta1.2.6 Companion already supports
\`Use last verified drum-transfer receipt (optional)\` for physical
transfer planning, but the offline drum editor also needs an
editable, up-to-date \`.bbdk\` baseline.

### New offline tool: receipt → current 16-drum .bbdk

\`scripts/beta126_fm816_resume_from_verified_receipt.py\`
does the following, independently of the GUI and *without any MIDI*:

- Pins the exact audited FM816 FWSC and checks the original source
  BBD1 and JLFS CRC16s.
- Reads the real first-swap \`manifest.json\`,
  \`physical_transfer_receipt.json\`, \`old_drums.bbd1\` and
  \`new_drums_expected.bbd1\`. Verifies both exact old and new
  229,376B banks, 16 complete audio CRCs/lengths/rates and the BN25
  twin metadata CRC32/nonce structure.
- Decrypts/reencrypts the exact FWSC flash image to calculate
  every changed **encrypted raw physical NOR sector**, and validates
  its original saved \`old_sector_NN_HEX.bin\` against the actual
  receipt ledger, manifest and final physical CRCs.
- Proves unselected drums in the old and new bank are identical.
- Exports all 16 current u-law voices, lengths and names as a NEW
  \`.bbdk\` compatible with the existing 16-drum editor.
  The working old kit, firmware and receipts are NEVER overwritten.
- Optional \`--probe --port Felucca\` calls ONLY FM816 identity,
  USB05 CAPS and double-READ on the changed physical sectors,
  comparing all physical bytes to the receipt's final expected
  encrypted contents. **No BEGIN/SELECT/DATA/SEAL/VERIFY,
  no NOR erase/program and no M-UPGRADE.**

Regression tests use an independent synthetic FWSC/physical receipt
and validate that editing Pad03 from the restored kit preserves
the previously modified Pad02 sound. Tests also refuse tampered
old physical sector receipts, lost readback proof, wrong sector
order, corrupted BN25 bank or unexpected output overwrites.

**135/135 host tests PASS**, GitHub Actions run
\`42907238194\` at commit \`01380db15d\` (new code + tests).

### Next owner Mac: no firmware update, no NOR writes

Use the exact folder displayed by the first Companion transfer's
\`PASS\` line; the screenshot showed:

\`~/Documents/FM1 B-Boy/Beta126_Drum_Backups/Pad02_20261110T212610234922Z\`

The following runs entirely OFFLINE:

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap

RECEIPT="$HOME/Documents/FM1 B-Boy/Beta126_Drum_Backups/Pad02_20261110T212610234922Z"

python3 scripts/beta126_fm816_resume_from_verified_receipt.py \
  --receipt "$RECEIPT" --check

python3 scripts/beta126_fm816_resume_from_verified_receipt.py \
  --receipt "$RECEIPT" \
  --export-kit "$HOME/Documents/FM1 B-Boy/Drum Kits/FM816_Current_After_Pad02_Snare.bbdk"
\`\`\`

STOP if path does not exist or hashes differ. Don't substitute a
different Pad02 folder without confirming it's the actual first
successful physical receipt. If the new \`.bbdk\` name already exists,
choose a new filename instead of overwriting.

For an additional **READ-ONLY physical validation** (optional,
requires FM816 booted and Felucca available in MIDI input and output):

\`\`\`bash
python3 scripts/beta126_fm816_resume_from_verified_receipt.py \
  --receipt "$RECEIPT" --probe --port "Felucca"
\`\`\`

If all pass, in the existing Beta1.2.6 Bank Transfer → 16 Drum Kit
editor select **Open saved drum kit** and choose the NEW
\`FM816_Current_After_Pad02_Snare.bbdk\`. Prepare another pad offline;
for actual transfer planning also select **Use last verified
drum-transfer receipt** and choose the EXACT first-swap folder.
Then preview only. This must leave physical Pad02 unchanged and
reject any plan that touches its audio sectors. A second physical
transfer is not performed by this procedure.

The first physical success does not solve power-loss interruption;
the four-sector app-tail update is still non-atomic and no
independent corrupt-app recovery route has been demonstrated.


## 10 November 2026 — OWNER CONFIRMS SECOND PHYSICAL SWAP + BOTH PERSIST

**Actual FM816 owner observation:** "Swapped with no issues. Switched off
and on and both recently swapped sounds play loud and clear :D Whoop!"

This confirms a SECOND successful physical drum replacement via the
Companion workflow. Critically, after switching the FM-1 off and on,
BOTH the earlier custom sound (Pad02 snare) and the newly swapped sound
still play. This is the first owner-confirmed **sequential multi-pad
persistence** result, rather than merely an offline second-swap plan.

The second physical pad number, sample identity, receipt directory,
wire logs, SHA-256 and raw-NOR sector readback hashes were NOT
supplied in this message. Do not invent them; obtain/verify the
second transfer's `physical_transfer_receipt.json` if needed for
a third sequential swap. The most recent physical receipt / current
updated .bbdk must be the source for every subsequent edit, rather than
reusing the original Pad02 receipt or the original pre-swap kit.

**Hardware status now:** two sequential pad swaps and power-cycle
persistence both confirmed by owner; sample audio for both confirmed.
Still unverified: power-cut during a NOR update, independent
corrupt-app bootloader recovery, and exhaustive behaviour of all
16 drum pads / ABC / DX7+Bass / projects. No new FWSC flash was
needed between the two swaps.

Near-term preference: retain exact working FM816 firmware and
complete Companion as a known-good checkpoint. Continue small
functional validation and ease-of-use work before cosmetic redesign.
