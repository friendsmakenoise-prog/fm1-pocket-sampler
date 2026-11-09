# FM816 — First physical boot and read-only USB05 validation

Date: 9 November 2026. **Manual firmware trial files are verified.**
Physical FM-1 still runs **FM814**. No firmware installation, NOR drum
write or manufacturer download-mode recovery has occurred in this phase.

Owner Mac \`beta126_fm816_prepare_manual_trial.py --check\`, \`--prepare\`,
and \`--verify\` all passed; the second verify confirmed the staged
files after creation.

## Exact pinned candidates (DO NOT SUBSTITUTE)

- Candidate firmware: \`hardware/ac791n/build/beta126_fm816_manual_trial/FM816_OnePad_Drum_Writer_MANUAL_TRIAL_CANDIDATE.fwsc\`
- SHA256 \`059ed626b03004e5e3bef67d9cfa5c3f4c9f99655b1e28cd7607c0f29a5cf840\`
- Known-good working FM814 rollback:
  \`hardware/ac791n/build/beta126_fm816_manual_trial/FM814_Known_Good_ROLLBACK.fwsc\`
- SHA256 \`33df635e4c71dd8a661a7522165d9541a8081edd08abe0fe042abbfc55c3fad7\`
- Full original four-bank physical snapshots:
  \`hardware/ac791n/build/beta126_fm816_manual_trial/FM812_PreTrial_Four_Bank_Backup/\`
- Static Kick01 BBD1 SHA256:
  \`93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db\`
- First planned pad: **physical 02 SNARE**, original factory
  sequencer/voice mapping preserved, offline new kit:
  \`FM812_Drums_Pad02_Edited.bbdk\`
- Audio and metadata sectors \`0x6B000,0x6C000,0x5A000,0x5B000\`.

Exact FM816 native linked app 345424B, free RAM 3504B, free
code-to-bank gap 6544B, independently audited UFW/JLFS/ROM.
No installed full Beta 1.2.5 app is modified by this process.

## Two genuinely separate hardware milestones

### A — *Optional owner-approved firmware install and boot check*

The **review-only** FWSC is not automatically authorised by a PASS
and was not installed by any Python tool. The owner must separately
accept the physical flash risk and use only the already familiar
manufacturer's M-UPGRADE GUI to select the EXACT candidate above.
Retain stable power and the rollback + four sound banks, and expect
M-UPGRADE to reset user sound banks. Avoid M-Flasher's unresponsive
"download-mode" message, direct NOR shell writes and experimental
automatic firmware flash operations.

Immediately after a **successful** manufacturer firmware installation,
before any drum writes:
1. Confirm physical boot to Home, normal key/pad/transport/audio.
2. Read identity: **FM-1_816**. STOP if anything else.
3. Confirm original custom Kick01 and remaining 15 drum sounds.
4. Recover A/B/C, DX7+Bass only through the full existing Companion
   backup restore workflow if the updater reset them.
5. Do NOT press Companion's \`TRANSFER one drum to FM816\` yet.

**Risk:** loss of power or app integrity during later NOR rewrites may
leave both JLFS checksums invalid and device unbootable.
Manufacturer bootloader recovery from that failure remains unproven;
FM814 rollback files are NOT proof recovery will be possible.
Owner chose to defer full-chip backup.

### B — Separate post-boot READ-ONLY wire/physical-sector test

New tool: \`scripts/beta126_fm816_physical_readonly_probe.py\`.
Only permitted operations: original identity 0x11; newly compiled
USB \`0x05 CAPS\` and \`0x05 READ\`. NO BEGIN/SELECT/DATA/SEAL/VERIFY
and no NOR erase/program, M-UPGRADE or firmware file creation.

**Before firmware install — OFFLINE ONLY:**

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v
python3 scripts/beta126_fm816_physical_readonly_probe.py --check-offline
\`\`\`

**After a separate and successful physical FM816 firmware installation:**

\`\`\`bash
python3 scripts/beta126_fm816_physical_readonly_probe.py --list-ports
# For a port that appears as "Felucca" in BOTH input and output:
python3 scripts/beta126_fm816_physical_readonly_probe.py --probe --port "Felucca"
\`\`\`

The probe verifies hardware-reported FM-1_816 identity, 0x05 CAPS,
reads each changed physical encrypted 4KiB sector twice and compares
all bytes against the audited FM816 source. It prints four physical
sector SHA256s, then only if ALL match prints:

\`PASS FM816 PHYSICAL USB05 READ-ONLY FOUR-SECTOR PREFLIGHT\`.

If a port has a different name, use the exact name returned by
\`--list-ports\`; never guess an endpoint.
A failed or missing reply must STOP the trial, not trigger a write.
No real device replies have been observed yet.

Tests: GitHub Actions run 42717997890 at commit
\`aef1276e6be3c42b41ad152534494722ca31440d\` reported
**130/130 tests PASS**, including mocked raw physical mismatches and
wrong-device-identity refusal. They cannot prove USB 0x05 timing or
RAM-executed flash programming on AC791N hardware.

### C — Physical SNARE 02 write remains a separate later decision

Only after A and B are successful and the EXACT four-sector
source bytes match the installed FM816, review the entire write
failure path and obtain separate owner confirmation for the
irreversible 4-sector trial. A physical write is NOT started by any
command in this document. Do not infer live write safety from a
read-only preflight.
