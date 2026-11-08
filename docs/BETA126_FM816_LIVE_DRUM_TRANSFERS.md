# Beta 1.2.6 / FM-1_816 — experimental live individual drum transfers

**8 November 2026 · SOURCE + HOST TESTED · NOT YET JIELI-LINKED OR FLASHED.**

Owner explicitly chose to continue toward physical individual-pad swapping without
M-Flasher's full 1 MiB backup; known-good FM814 and the physical A/B/C and
DX7+Bass four-bank sound archives are retained. M-Flasher identified the
USB MIDI Felucca port but its download-mode SysEx did nothing. Do not
pretend that independent ROM recovery has been verified.

## Implemented on existing feature branch

FM816 extends FM814/FM815 with **actual guarded NOR transaction code**,
rather than only a CRC-neutral offline image.

- \`hardware/ac791n/project/beta126_drum_wire_core.h\`: new, isolated SysEx
  namespace \`7D 42 42 05\`; physical drum key 1–16, protected BBD1
  sector whitelist, 14-bit nonce, 7-bit/nibble framing, strict checksum
  and order, 4KiB old/new raw CRC32 before and after each sector,
  32-byte per-message raw NOR programming, and irreversible erase only
  after old-physical-byte CRC matches.
- \`hardware/ac791n/project/beta126_drum_firmware.c\`: source-only native
  adapter to existing RAMFN SPI0 erase/program patterns; HOME+SELECT
  physical chord; idle transport, notes and playback required; original
  ROM drum pointers retained before BBD1 mount, restored before erasing;
  final new 16-voice BBD1+BN25 check and exact original nested JLFS
  app.bin + app_area CRC16 equality before returning to the user bank.
- \`scripts/beta126_fm816_drum_writer.py\`: complete FM812-derived
  source/native link/optional FWSC review builder, unique FM-1_816
  identity, exact original custom Kick01 pinned BBD1, unchanged ROM
  fallbacks/ABC/DX7+Bass/FX/projects/USB 0x03/0x04. Native code growth
  is allowed only with a **4KiB gap before BBD1**, never touching the
  56 drum sectors; requires at least **3072 B free RAM**. Actual
  macOS JieLi linker decides if this fits.
- \`companion/bboy_beta126_drum_wire.py\`: reconstruct final BN25
  one-pad replacement from loaded 16-pad kit, solve CRC-neutral nonce
  and produce exact ENCRYPTED physical 4KiB target sectors; only
  selected pad audio sectors and the two metadata sectors can differ.
  Orders audio first then metadata sector 0 and sector 1; provides
  strict 0x05 packet and ACK codec.
- \`companion/beta126_drum_swap.py\`: physical client backend, refuses
  all firmware identities except **FM-1_816**; double-reads all affected
  physical NOR sectors before BEGIN, saves complete old and expected
  new BBD1 plus raw old sector files on Mac, demands explicit typed
  acceptance of app-flash risk and the on-device HOME+SELECT chord,
  sends each sector with nonce, old/new CRC32 and 128 32-byte data
  frames, verifies each sector, verifies final BN25/dual JLFS,
  independently reads every new sector and saves a transfer receipt.
  This is NOT yet wired into the installed Beta 1.2.5 Companion GUI.
  The intended later button belongs inside its existing 16-Drum tab.

**No command in this stage has flashed or communicated with the unit.**
FM814 remains the working physical firmware. The existing complete
Companion remains installed and intact.

## Host test evidence

At commit \`ec0597f20\`, GitHub Actions run \`42519512483\`
reported **108/108 tests PASS** (8 November 2026). The C harness
simulates three 4KiB sectors, each requiring an erase, 384 physical
32-byte page-contained program calls, wrong-pad rejection, physical
chord gating, checksum readback, safe retransmissions for lost
BEGIN, SELECT, DATA, SEAL acknowledgements, and VERIFY. Additional
Python tests verify new full FWSC geometry, exact 16 original ROM
fallbacks, new identity, CRC-neutral encrypted transfer manifest and
per-pad pre-erase file backup.

These are MOCK/HOST tests, not actual AC791N flash timing or audio.

## Next Mac commands — native LINK REVIEW ONLY

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap

python3 -m unittest discover -s tests/beta124 -v

python3 scripts/beta126_fm816_drum_writer.py --source-only
python3 scripts/beta126_fm816_drum_writer.py --link-review
\`\`\`

Expected source pass and then native JieLi link; report must state
app bytes, RAM free >=3072 and code-to-BBD1 gap >=4096.
**Do not flash an older FM815 review file.** If source or link
STOPs, return the exact STOP/error output, do not weaken the bounds.

After a successful native link, optional separate owner review-only
packaging requires the exact same Kick01 kit used in FM814:

\`\`\`bash
python3 scripts/beta126_fm816_drum_writer.py \
  --package-review-only \
  --kit "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_Drums_Pad01_Edited.bbdk"
\`\`\`

That output is **REVIEW_ONLY_DO_NOT_FLASH**, and requires an independent
whole-image auditor before any owner-controlled M-UPGRADE. A successful
package build alone is not a hardware trial approval.

## Critical physical limitations

- BBD1 remains inside CRC-checked \`app.bin\`. The final image's two
  JLFS CRC16 values stay unchanged, but **intermediate states do not**.
  Past rehearsal showed 12/12 complete-sector interruption states
  invalidating boot CRC. FM816 includes no independent bootloader.
- The existing Stage BI RAMFN flash adapter worked on user NOR, but
  in-place NOR erase from the **running XIP app** is not yet tested.
  Physical flash-chip identification and re-entrant execution safety
  remain unresolved.
- A full-chip backup was *deferred by owner preference*; this new
  client instead saves the exact old BBD1 and all affected raw sectors
  before BEGIN. This protects the sounds as files, not bootloader recovery.
- Neither firmware package nor USB client has been exercised on a
  physical FM-1. A future hardware trial requires explicit permission
  for **its exact FM816 SHA** and for one specific pad-transfer attempt.
- FM816's complete Companion GUI is NOT yet installed. The backend
  will be wired into the existing 16-Drum Kit tab after native
  link/package verification; there will be no detached application
  or cosmetic redesign.
