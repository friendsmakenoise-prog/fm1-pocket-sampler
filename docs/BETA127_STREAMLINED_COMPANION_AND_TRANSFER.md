# Beta 1.2.7 — simplify the *complete* Companion, speed up FM816 drums

**10 November 2026, development checkpoint — host-tested only.** Physical
FM816 remains the same SHA-pinned, proven firmware; NO firmware relink,
M-UPGRADE, new NOR geometry or bootloader replacement. **Both owner
custom Pad02 SNARE and Pad09 K SUB survived power cycling.** In owner
GUI screenshot second update used \`48_KCK12.wav\`, new physical Pad09 kit,
prior Pad02 receipt and seven sector writes: \`0x6F000,0x70000,0x71000,
0x72000,0x73000,0x5A000,0x5B000\`. Second transfer completed with
positive sector readback and was audibly persistent on the hardware.

## What Beta1.2.7 changes

The old Bank Transfer → 16 Drum Kit page contained TWO stacked sections:
the legacy FM812 *offline-only* drum editor and an experimental FM816
physical drum writer requiring user to choose \`.bbdk\`, FWSC, prior
receipt, preview, transfer, affirmative popup, typed phrase, and then
physical HOME+SELECT. Many captions still claimed the firmware was
FM805/FM814 or no physical NOR writer existed, even though this was no
longer true for FM816.

New \`companion/bboy_beta127_drum_ui.py\` replaces that pair of panels
in the COMPLETE Bank Transfer app with a normal **Drum Samples**
workflow:

1. Choose physical pad (01–16).
2. Choose PCM WAV (optional start and length).
3. **Send to FM-1** (or optional *Preview change*).

The current exact 16-pad BBD1 bank comes automatically from the NEWEST
successful physical receipt saved in
\`~/Documents/FM1 B-Boy/Beta126_Drum_Backups/\`. The original baseline
custom Kick01 bank is used ONLY when no physical receipts exist.
The installed SHA-pinned FM816 FWSC is found from either of the two
known validated Mac firmware build folders, no repetitive file-picker.
Latest-receipt selection fails CLOSED on an incomplete/corrupt newest
folder; a prior snapshot is never silently chosen. Old bank is matched
against the ACTUAL physical device before the first erase. The
original source and previous receipt files are untouched.

Advanced (folded by default) retains firmware/receipt overrides,
current-kit \`.bbdk\` export and a two-source-read **Extra verification**
option. There is no longer a human typed \`I ACCEPT ...\` phrase or
redundant pre-transfer warning dialog. The single retained physical
HOME+SELECT confirmation explicitly states that a failed/interrupted
app-area write can make the instrument unable to boot.

## Transfer-time improvement without changing firmware

Current 1.2.6 per 4KiB physical sector:
- 128 × 32-byte raw NOR READ requests (first pre-erase);
- another 128 × READ (duplicate stability/backup check);
- 128 × DATA writes with device-side per-32B acknowledgement;
- another 128 × READ after VERIFY, independent byte-exact host readback.

New **standard** 1.2.7:
- ONE pre-erase read (128 requests) checked against exact expected
  encrypted physical sector bytes and CRC32, then stored as original
  raw-sector rollback copy;
- all original 128 acknowledged 32-byte NOR DATA frames;
- the FM816 C receiver still gates physical HOME+SELECT, key ownership,
  idempotent replay, original full BBD1 CRC, independent OLD 4KiB sector
  CRC before erase, and NEW full 4KiB sector CRC at SEAL;
- final BN25 + app.bin and app_area JLFS CRC16 VERIFY unchanged;
- independent byte-exact full 4KiB post-VERIFY host readback retained.

**3 streams/sector instead of 4 (25% fewer bulk data exchanges)** in
standard mode. USB setup, MIDI latency, flash erase, write and CRC
execution still take time; no tested percentage reduction in elapsed
seconds is claimed. Existing **Extra verification** uses exactly the
previous two pre-erase reads. Source-read count is recorded in manifest
and receipt, and newer receipt auditors permit single source read
ONLY if independent physical post-write readback is attested. Source
mismatch still FAILS BEFORE BEGIN. No firmware/flash safety checks,
per-sector CRC, or post-VERIFY data checks were removed.

The host Python mock emulates a complete physical send with both
source modes, asserts an exact read-count reduction and unchanged
128 × DATA per sector, checks local receipt continuity and rejects
wrong actual old NOR bytes before BEGIN. Synthetic app and kit
tests verify that auto-import of current BN25 bank preserves previous
pad modifications.

## New app, existing full Companion retained

Installer:
\`scripts/install_beta127_streamlined_companion.py\`.

It clones the existing COMPLETE installed
\`B-Boy Companion Beta 1.2.6 FM816 Drum Transfer Lab.app\` into a NEW
\`B-Boy Companion Beta 1.2.7 FM816.app\` with distinct bundle
identifier. It NEVER overwrites 1.2.6 or the older 1.2.5 app.
Only the Drum UI import, friendly completion text, legacy window label
(if exact match) and sender module are updated; new workflow and UI
modules are copied. Main A/B/C and DX7+Bass services, sampling/
recording, sequencing, Projects, USB, FX and waveform editors remain.

**This is a FIRST simplification slice, not a redesign of every tab.**
We should audit other obsolete lab sections after this smaller new
Companion is actually run on the owner's Mac, then consolidate
duplicate transfer controls and plan the final visual/cosmetic pass.

## Next owner Mac — offline app clone only

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v
python3 scripts/install_beta127_streamlined_companion.py --check
python3 scripts/install_beta127_streamlined_companion.py --install
python3 scripts/install_beta127_streamlined_companion.py --check
open "$HOME/Applications/B-Boy Companion Beta 1.2.7 FM816.app"
\`\`\`

Inspect Bank Transfer → 16 Drum Kit; it should show **Drum Samples**
with pad/WAV/Send and folded Advanced. Preview a **different** WAV and
pad only; leave physical Send untouched until this clone is checked.
The current bank should resolve from the most recent physical Pad09
receipt automatically; do NOT use the stale Pad02 receipt for a third
swap. Confirm the remaining Companion tabs still work.

If the default firmware/receipt location is absent, the UI's Advanced
controls allow selecting the exact reviewed FM816 .fwsc and correct
latest physical receipt. Failure to find a current receipt must STOP
before writing. No prompt to install new FM816 firmware should occur.

A later owner-operated speed comparison can exercise one simple drum
transfer in Beta1.2.7 and compare real elapsed times to the original
Beta1.2.6, but **do not assert hardware time savings or power-cut
recovery based on host tests**. Interrupted multi-sector app writes
are still non-atomic, and corrupted-app bootloader recovery remains
unproven. The original 1.2.6 may be reopened anytime if the new
interface is unsatisfactory.
