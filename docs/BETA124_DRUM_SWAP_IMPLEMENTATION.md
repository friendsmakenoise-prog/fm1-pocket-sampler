# Beta 1.2.4 — 16-pad drum swap: host implementation and NOR allocation gate

**Status (5 November 2026): SOURCE IMPLEMENTED; GITHUB LINUX HOST CI PASSED ON FIRST COMPLETE SUITE AFTER C-LITERAL PARSER FIX; PHYSICAL WRITE BLOCKED.**
Branch: \`feature/beta124-drum-swap\`, based on the separate FM812 DX7+Bass development branch.
Owner's working FM-1_812 image, restored A/B/C, 50 DX7 voices + 10 Bass
voices, projects and original full Beta123 Companion are **untouched**.

## Audited original drum architecture

The 16 original FM812 drum samples are G.711 μ-law encoded **inside the
firmware application**, not in the swap-enabled NOR banks. The canonical
source is \`hardware/ac791n/reference/FM793_verified_source.c\`;
FM812 descends from the same drum arrays with only the DX7/Bass ROM
migration. The original drum audio totals **188,498 bytes**, split over
16 variable-length voices with sample rates of 12,000/16,000/24,000 Hz.

| Internal voice | Sound | Original bytes | Rate Hz | Fixed future capacity |
|---:|---|---:|---:|---:|
| 0 | RIM | 6563 | 24000 | 8192 |
| 1 | SHAKER | 9617 | 24000 | 12288 |
| 2 | CONGA | 5740 | 16000 | 8192 |
| 3 | OHH | 16080 | 24000 | 16384 |
| 4 | CHH | 1611 | 24000 | 4096 |
| 5 | CLAP | 9622 | 16000 | 12288 |
| 6 | SNARE | 5274 | 16000 | 8192 |
| 7 | KICK | 5122 | 16000 | 8192 |
| 8 | K SUB | 16832 | 16000 | 20480 |
| 9 | S THICK | 7946 | 16000 | 8192 |
| 10 | CHH LOFI | 7658 | 24000 | 8192 |
| 11 | BONGO | 10393 | 16000 | 12288 |
| 12 | CRASH | 49879 | 12000 | 53248 |
| 13 | RIDE | 21286 | 24000 | 24576 |
| 14 | TRI | 7619 | 24000 | 8192 |
| 15 | THUMBS | 7256 | 16000 | 8192 |

**Original physical key 1..16 -> internal voice:** \`[7,6,4,3,2,5,1,0,8,9,10,11,12,13,14,15]\`.
We edit the internal sound reached by each physical key. The original
sequencer lane, recorded pattern, mutes, levels, velocity and tuning are
not moved. The old FM784 drum editor already documented this mapping;
the Beta124 implementation shares the working Companion's G.711
encoder rather than inventing a new drum codec.

## BBD1 host bank format (DESIGN, NOT FLASHABLE)

16 fixed-size, independently padded sound slots. All offsets are
*relative to the hypothetical start of a bank*, **not absolute flash
addresses**.

- 2 × 4,096-byte metadata sectors, reserved for eventual interrupted
  update recovery; the offline fixture contains identical copies
- 16 padded pads = 54 × 4,096-byte sectors = 221,184 bytes
- **Total bank: 56 sectors = 229,376 bytes (224 KiB)**
- Metadata includes \`BBD1\` magic/version, exact bank size, per-voice
  relative offset, fixed capacity, actual length, original playback
  rate, G.711 CRC32 and short label, plus CRC32 over metadata
- Packed raw μ-law is stored only in its own per-pad partition;
  all unused padding must be FF. The unpacked reference ROM kit
  can be reproduced exactly in a \`.bbdk\` archive.

An offline \`.bbd1\` fixture can be assembled and verified, but is
**not a FWSC**, is not accepted by M-UPGRADE and cannot be sent to
hardware. Two metadata sectors alone do NOT prove atomicity; firmware
writer/journal, migration and interrupted-erase recovery still need
design and independent testing.

### Critical physical storage STOP

The 1MiB flash is already accounted for: boot/JLFS/app/CFG
\`0x00000..0x92FFF\`; OEM VM \`0x93000..0x96FFF\`; projects
\`0x97000..0x9FFFF\`; sample A \`0xA0000..0xB2FFF\`, B
\`0xB3000..0xC5FFF\`, C \`0xC6000..0xD8FFF\`; DX7+Bass
\`0xD9000..0xDAFFF\`; remaining \`0xDB000..0xFFFFF\`
is manufacturer/USR/VM/settings or otherwise unproven.
**No authenticated contiguous 56-sector non-overlapping drum region
is available.** A flash sector being FF is not authorization to write.

The 8,000 bytes saved by moving FM812 DX7/Bass ROM to NOR is
*application headroom*, not a 224 KiB freely writable bank. Even if
the drum ROM were removed, editing the manufacturer JLFS app-tail
sectors as ordinary NOR could break JLFS CRCs, XIP or M-UPGRADE.
A future release must make a deliberate choice: a validated
firmware-owned app-partition bank with updater/CRC integration,
a proven additional storage device, or a substantially smaller
approved override pool. **No addresses are guessed or enabled here.**

The FM812 installation also showed that M-UPGRADE may erase user NOR
sound data, so a future drum transfer must have complete ROM and user
kit recovery even if a firmware update wipes the whole bank.

## Implemented files

- \`companion/bboy_beta124_drum_bank.py\`: canonical ROM extractor,
  per-pad WAV preparation, SHA-verified immutable 16-pad \`.bbdk\`
  archives, exact non-identity physical mapping, bounded per-pad rate
  conversion, and strict \`.bbd1\` geometry/CRC inspection.
- \`scripts/beta124_drums.py\`: extraction, offline one-pad replacement,
  whole-kit verification, host image assembly and validation CLI.
- \`scripts/beta124_drum_storage_audit.py\`: all-sector classification,
  optional proposed-address collision report; no approved allocation.
- \`companion/bboy_beta124_drum_ui.py\`: third **16 Drum Kit (offline)**
  subtab INSIDE the existing full Companion Bank Transfer page,
  sharing its 16 drum mapping and offline kit functions.
- \`scripts/install_beta124_drum_companion.py\`: separately clone and
  sign the full installed FM812 Companion; never patch the working app.
  Original DX7 patch editor, Bass controls, A/B/C transfers and other
  Companion tabs are retained.
- \`tests/beta124/test_drum_bank.py\`: host-only checks for exact ROM
  sizes, key mapping, 16 isolated replacements, archive round-trip,
  per-pad WAV constraints, native C/Python BBD1 parity, full Companion
  offline-tab patch safety, exhaustive storage collisions and image
  corruption rejection.
- `.github/workflows/beta124-drum-tests.yml`: automated offline Linux
  host tests plus original 16-pad extraction and complete BBD1 fixture
  verification. No device USB or flash access.

## Owner Mac preflight checkpoint — 5 November 2026, 21:00 GMT

The owner ran the preflight on the actual Mac checkout and supplied these
results. **All 16 Beta124 host unit tests PASSED** (`Ran 16 tests in
0.905s / OK`). The byte-exact source check returned:

```
PASS: actual generated FM812 source retains all 16 authentic ROM drums byte-exact
FM812 generated source SHA-256: 56f62bacac9f8caf948a82f01250e4983c79d17d887fcef5940533748c85d18f
Reference source SHA-256:       e2e4bff942fd271dfd9726159c74a8420baa502d9b2d578c5a599a57b8ff34c6
NO USB / NO NOR WRITES / NO FIRMWARE CHANGES
```

The read-only 1 MiB flash map audit also PASSED its own safety assertions
and returned **approved_writable_drum_allocation=false**,
**approved_ranges=[]**, proposed BBD1 allocation **229,376 bytes = 56
× 4,096-byte sectors** and **physical drum transfer BLOCKED**. The
audit intentionally confirms that no 56-sector range is *presently
certified* writable; it does **not** prove that app/JLFS repacking,
external storage, or a smaller rigorously reviewed allocation could
never work.

**Status achieved:** source parity verified ON OWNER MAC and offline
logic tests PASS. The owner has not yet supplied results for extracting
the on-Mac `FM812_Original16.bbdk` archive, running the full Companion
installer `--check`/`--install`, or opening the drum editor on macOS.
Do not mark those as hardware or UI tested yet.

**Next exact gate (Mac-only):**

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
mkdir -p "$HOME/Documents/FM1 B-Boy/Drum Kits"
python3 scripts/beta124_drums.py extract --out "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_Original16.bbdk"
python3 scripts/beta124_drums.py inspect --kit "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_Original16.bbdk"
python3 scripts/install_beta124_drum_companion.py --check
python3 scripts/install_beta124_drum_companion.py --install
open "$HOME/Applications/B-Boy Companion Beta 1.2.4 FM812 Drum Lab.app"
```

The `--install` operation clones the **complete** working FM812
Companion to a new app, adds only the offline drum-kit tab and verifies
macOS codesigning; it does not modify the existing app or FM-1 NOR.
If the destination .app already exists, the installer safely refuses
to overwrite it; in that case reopen the existing clone rather than
re-running `--install`.

## macOS next steps (no device access)

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch --track origin/feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v
python3 scripts/beta124_drums.py verify-fm812-rom
python3 scripts/beta124_drum_storage_audit.py
mkdir -p "$HOME/Documents/FM1 B-Boy/Drum Kits"
python3 scripts/beta124_drums.py extract \
  --out "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_Original16.bbdk"
python3 scripts/beta124_drums.py inspect \
  --kit "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_Original16.bbdk"
python3 scripts/install_beta124_drum_companion.py --check
python3 scripts/install_beta124_drum_companion.py --install
open "$HOME/Applications/B-Boy Companion Beta 1.2.4 FM812 Drum Lab.app"
\`\`\`

Example **offline-only** swap for physical key 1 (KICK):
\`\`\`bash
python3 scripts/beta124_drums.py replace \
  --kit "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_Original16.bbdk" \
  --key 1 --wav "$HOME/Music/my_kick.wav" \
  --out "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_OneNewKick.bbdk"
\`\`\`
Output is a DIFFERENT, newly verified archive. The other 15 encoded
drums remain byte-identical. Existing originals are never overwritten.

**No physical transfer button is provided. Do not flash BBD1, do not
overwrite FM812, and do not relabel these as physical device tests.**

## Owner Mac offline kit PASS; Companion destination guard fix — 6 November 2026

The owner reported **`PASS: all 16 drum sounds validated offline`**
from the real macOS kit validator. The next `--check` reported:

```
STOP BETA124 Companion: STOP FM812 BETA124 Companion:
destination must be a NEW separate .app under existing directory
```

The original installer demanded that the destination not exist
even for its *read-only* `--check` command. This is a **host installer
destination condition**, not a sample-kit, ROM, NOR or firmware failure.
This status alone does not distinguish an already-existing destination
from a missing/symlinked `~/Applications` directory.

Fix committed on Beta124 branch:
- `--check` with an *unused* destination now verifies that the parent
  exists and is not a symlink, source is the complete FM812 Companion,
  drum modules parse, and the full Bank Transfer patch preserves the
  DX7/Bass interface.
- `--check` with an *existing* destination verifies the app's correct
  Beta124 bundle identifier, native launcher, original complete
  Companion runtime, exact patched Bank Transfer module and exact
  repository drum extension modules. It is read-only and neither
  launches the app nor modifies it.
- `--install` still **refuses any existing destination**; never
  overwrites or deletes a working app. Users can reopen an existing
  verified clone or supply a separate unique destination.
- Clearer errors distinguish non-`.app` targets, missing parent,
  symlink destination and existing mismatched/stale clone.
- Regression tests ensure existing-clone `--check` can succeed while
  destructive `--install` remains blocked.

Next on the Mac:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v
python3 scripts/install_beta124_drum_companion.py --check
```

If `--check` says the normal destination is **available**, run
`python3 scripts/install_beta124_drum_companion.py --install`.
If it reports an **existing verified clone**, open that existing
`.app` directly; do **not** rerun `--install`.
If the destination contains a foreign or stale app, keep it intact and
pass a new unique `--destination-app` under `~/Applications`
for both `--check` and `--install`.

No device writes, firmware flashing or drum NOR allocation are enabled
by the fix.

## Hardware acceptance (future, pending allocation and owner consent)

1. Preserve current complete FM812 NOR archive, firmware rollback,
   and existing drum ROM kit off-device.
2. Independently prove writable region ownership, OTA retention,
   protected code/VM/USR boundaries, atomically recoverable state and
   bounded 4K erase/program timing while audio is idle.
3. Ensure drum playback uses validated NOR only while mounted and
   retain the exact original ROM fallback until full migration passes.
4. Native JieLi toolchain link, code/RAM/cycle margins, sysex identity
   and preflight; do not alter FM812 until verified.
5. Controlled *single Kick* physical transfer with physical buttons
   and readback; verify power-cycle playback and the other 15 drums,
   recorded sequence timing, mutes, FX and project Save/Load.
6. Test interrupted transfers and recovery before any 16-pad full-kit
   rollout. Build a safe restore workflow for future M-UPGRADE wipes.

CI checkpoint: the initial workflow found a bug in parsing historical
C unsigned integer literals (e.g. `24000u`). That parser was fixed in
commit `331a853f`. A subsequently added full Companion synthetic
integration test exposed a mock indentation mismatch, which was
corrected, along with the clone installer's expected `B-BOY` title
marker. The final GitHub workflow **PASSED all 16 host unit tests**
on commit `b9f36395` (run `42094339848`), including the native
C/Python parser parity test, 16-key map preservation, source ROM
extraction, replacement isolation, full Companion patch guard and
exhaustive protected-flash collision checks. The same workflow
**PASSED 16-drum .bbdk extraction/inspection and .bbd1 image creation/
inspection**. Historical ROM source SHA-256 in this run:
`e2e4bff942fd271dfd9726159c74a8420baa502d9b2d578c5a599a57b8ff34c6`.

The generated FM812 source-to-ROM **byte-parity check has not yet
run on the owner's Mac**; that locally generated firmware source is
not tracked in Git. The full macOS Companion clone has also not yet
been installed or checked on the owner's Mac. Beta124 remains
source/host-only, with no hardware transfer or firmware image.
