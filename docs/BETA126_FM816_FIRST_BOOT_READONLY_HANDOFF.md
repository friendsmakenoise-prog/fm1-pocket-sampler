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


## 9 November 2026 — OWNER PHYSICAL FM816 USB 0x05 READBACK PASS

Owner's Mac reported \`--list-ports\` with \`Felucca\` in BOTH MIDI
input and output lists (Ableton Push 2 also listed separately).
\`--probe --port "Felucca"\` returned:

\`PASS FM816 PHYSICAL USB05 READ-ONLY FOUR-SECTOR PREFLIGHT\`

The hardware identity gate succeeded (FM-1_816), USB05 CAPS was
acknowledged, and every one of the four app-tail physical NOR sectors
was read TWICE and matched byte-for-byte against the exact independently
audited FM816 FWSC source:

| Encrypted raw NOR sector | Two readbacks match expected SHA256 |
|---|---|
| \`0x6B000\` | \`78d985bd6ed8baa71d32c3ac218e15ea15aba963f14574ae216963d166166806\` |
| \`0x6C000\` | \`3b611510e4b10dd8dbce7b1d878e37be953c5efff38396f0d0123efac1abfd2b\` |
| \`0x5A000\` | \`a357a7a91f82a67610afc9260b33a8db828379457b2be72653f1709cbdb85f48\` |
| \`0x5B000\` | \`4bffbd346e2a16109975e056c4d1ac359b34d566196ece5626d3a9464f2c4fbe\` |

**This is physical device evidence**, not simulation. The only USB
write was SysEx request transmission to the device, not NOR/firmware
writes. The tool never sends BEGIN/SELECT/DATA/SEAL/VERIFY or ABORT.
No erase/program was attempted. Device display, sample audio, transport
and recovery details were not reported in this result and must not
be silently marked as tested.

### Re-reviewed first-write path (firmware already installed)

Production C receiver \`beta126_drum_wire_core.h\` checks the physical
key 02 sector whitelist, correct nonce/frame checksum/order and
HOME+SELECT on the Home page *before* BEGIN; \`b126_current_bank()\`
validates the mounted BBD1 and complete old CRC32 and captures both
current JLFS CRC16s; the receiver switches playback pointers back to
original ROM before any sector erase. Each SELECT checks that sector's
old raw CRC32 before irreversible erase; each 32-byte program uses the
existing RAMFN SPI flash-HAL pattern; SEAL checks full 4KiB raw CRC32;
final VERIFY validates BN25 and both original nested JLFS CRCs and
remounts the new bank.

The full Companion sender independently double-reads every 4KiB sector
before BEGIN and saves the old full bank and each old raw sector to
local files. The FIRST physical transfer proposal is:
\`0x6B000\`, \`0x6C000\` (audio) then \`0x5A000\`, \`0x5B000\`
(metadata). The tested sender accepts no other physical key changes.

**Critical outstanding risk:** A 4-sector update is NOT atomic.
An interrupted run invalidates boot-time app.bin CRCs; there is no
proven ability to enter ROM download mode from this device and recover
it. Physical RAMFN ERASE/PROGRAM and after-write remount have NOT
yet been tested. A "PASS" here is NOT permission or evidence that
those operations are safe, and an installed FM814 rollback file may
not be accessible from an unbootable instrument.

**Owner-controlled next action, separately from read-only probe:**
confirm normal FM816 boot/audio, original Kick01 and other drums,
ABC and DX7+Bass bank status, then deliberately decide whether to
try physical Pad02 \`Wdd_Snr.wav\` with continuous power and cable
connection. Use full Companion's FM816-specific typed warning and
physical HOME+SELECT. If a transfer STOPs after BEGIN/SELECT, DO NOT
casually reboot or retry another transaction: get the exact device
status/last sector/index first; even a non-power-loss failure may
make the installed application invalid on restart.


## 10 November 2026 — FIRST PHYSICAL INDIVIDUAL DRUM WRITE SUCCESS

**Owner-reported hardware milestone** (not a synthetic/CI test):
after a successful FM816 boot, physical USB05 identity/CAPS and four
double-NOR-sector-read preflight, owner used the full Beta 1.2.6
Companion to replace **physical Pad 02 SNARE** with the prepared
`Wdd_Snr.wav` one-pad kit. Owner explicitly reported:

> "Amazing! It works :) and persists :D BOOOOOOOMMMM!!!!"

This confirms, by owner observation, the replacement plays on the
physical FM-1 and remains present across the persistence check
(reboot/power-cycle as reported). The original app-tail write path
has therefore succeeded **at least once on actual FM816 hardware**.
Do not retroactively claim exact device status logs, receipt SHA,
post-transfer flash dumps, or other-bank verification that were not
supplied in this report.

Relevant scoped write addresses from the verified offline plan:
`0x6B000`, `0x6C000` (snare audio), `0x5A000`,
`0x5B000` (BN25 metadata). FM816 installed candidate fingerprint:
`059ed626b03004e5e3bef67d9cfa5c3f4c9f99655b1e28cd7607c0f29a5cf840`.
Physical custom-Kick01 original baseline BBD1:
`93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db`.

**Next engineering checks (no automatic changes):**
1. Preserve the complete local first-swap backup directory, especially
   `physical_transfer_receipt.json`, `new_drums_expected.bbd1` and
   the saved pre-erase physical-sector files.
2. Check Kick01 and other 14 drums, A/B/C, DX7+Bass, transport and
   save behaviour on the now-running FM816.
3. For the **second** physical pad replacement, start from the prior
   verified receipt and the last updated 16-pad bank; never go back to
   the old first-swap baseline. Keep an independent physical readback
   and compare ALL unchanged pads before BEGIN.
4. Review an interrupted-write recovery plan separately before treating
   this feature as robust. A successful four-sector transaction does
   NOT prove atomicity, bootloader recovery after an interrupted app-area
   write, or failure-free operation for every drum pad.
5. Only after functional confidence, complete the remaining small
   Companion/firmware tweaks and cosmetic redesign without replacing
   the known-good project architecture.

**Hardware proof status:** first one-pad write, audible replacement
and persistence = **owner-confirmed success**. Sequential second-pad
write, interruptions, flash recovery and exhaustive other-bank
retention remain unverified here.
