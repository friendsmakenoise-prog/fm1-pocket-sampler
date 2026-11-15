# Beta156 — FM819 authenticated candidate package (offline only)

## Confirmed result from owner's Mac

Owner's Beta155 native JieLi linker output, 15 November 2026:

```text
PASS B155 JIELI LINK PASS; EXPERIMENTAL REVIEW ONLY; NO FWSC
Review:
hardware/ac791n/build/beta155_fm819_fx_return_glow_review/
source-657f56b55b6446bfd67130068a695f7945cd103ebc93c8eaa9bb62714f066ad8/
Beta155_FX_Glow_Link_Review.json
Native app: 346000 free RAM: 10896 BBD1 gap: 5968
NO FWSC / NO USB / NO MIDI / NO NOR / NO FLASH
```

Compared with the **owner-tested FM818**: native application **+80 bytes**,
free static RAM **unchanged at 10,896 bytes**, BBD1 separation **-80
bytes**, now **5,968**. This fits the existing >=3KiB static RAM and
>=4KiB bank gap gates. The native binary SHA is *read dynamically from
the actual owner's JieLi linked file and matched against the saved
B155 receipt* — no invented hash or byte count.

Owner feedback on physically running FM818: stable nonflickering LEDs,
BAR/STEP glyph fully visible; FM819 experiment modestly raises native
glow pulse from 4µs to 6µs, lights FX dimly wherever the real handler
accepts it, and cycles Mixer → FX1 Delay → FX2 Crush → Drums. The
pinned single Timer5 input/LED scanner is preserved.

## B156 implementation

Branch `feature/fm819-b156-verified-package-review`, based on the
reviewed FM819 B155 source branch (NOT a replacement for existing
FM818 firmware or installed Mac Companion).

New files:
- `scripts/beta156_fm819_reviewed_package.py`
- `tests/beta124/test_beta156_fm819_reviewed_package.py`

Only two exact *real owner-generated* sources are acceptable:

1. The **known-good FM818** Beta153 UFW candidate:
   699,956 bytes, SHA-256
   `88b43a9c9794b5b931c65ef38733189bb8a0b25e01091c5f0d1499541391e039`.
   Its UFW identity, eight package member CRCs, complete decrypted app
   region, the two old `FM-1_818` identity tags, old linked native SHA
   `d23c8166e0b34b397edb14bbd1b5fcce686bf39d01958325db1f5d5b4e4ce097`,
   all JLFS rows/data CRC and the unchanged BBD1 SHA are verified.
2. The exact B155 linked source SHA-256
   `657f56b55b6446bfd67130068a695f7945cd103ebc93c8eaa9bb62714f066ad8`,
   **346,000-byte** native binary and saved Mac-native report with:
   `native_sha256` matching actual linked binary, glow pulse 6,000 ns,
   Timer5 10 kHz, Mixer FX-to-Drum return, full original
   USB/drum/bridge writer markers, static RAM 10,896 and BBD1 gap 5,968.

The only intended firmware changes are within plaintext app region
`[original.APP, original.BASE)`: replace previous FM818 linked native
with retagged B155 native `FM-1_819` (exactly two identity anchors)
plus unused `0xFF` padding. The existing native and its pristine
`0xFF` gap must **match byte-for-byte before modification**.

All original other flash bytes — samples, original BBD1 16-drums,
configuration, boot, VM, sound storage and user project data ranges —
are preserved byte-identically apart from the two required app/area
JLFS checksum headers. All other UFW members are unchanged. The
final `FM-1_819` package is re-parsed, decrypted, independently checked
against the new app, all retained nonflash members, BBD1 checksum and
exact original overall FWSC length.

A new **SHA-addressed offline review output** contains:
- `FM819_Beta156_FX_Return_Brighter_Glow_MANUAL_TRIAL_CANDIDATE.fwsc`
- `Beta156_FM819_Reviewed_Package.json`
- convenient `fwsc-<actual SHA>.zip` for upload and independent audit

Neither installer nor tests use USB, MIDI, NOR, M-UPGRADE or a physical
firmware update. The new package is **NOT flash-approved** until the
new full Companion is created and tested.

## Owner Mac command

The B155 source/native link already passed. On your existing checkout:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm819-b156-verified-package-review

python3 -m unittest discover -s tests/beta124 \
  -p 'test_beta156_fm819_reviewed_package.py' -q && \
python3 scripts/beta156_fm819_reviewed_package.py --package
```

If already on that branch, `git switch
feature/fm819-b156-verified-package-review` and `git pull
--ff-only origin feature/fm819-b156-verified-package-review`. Never
force reset or delete the private ignored build tree: it contains the
working FM818/B155 reference assets.

The script prints both the *real generated* firmware SHA-256 and the
ZIP path under `hardware/ac791n/build/beta156_fm819_reviewed_package/`.
**Upload that exact ZIP** (or paste the full STOP message) to permit
independent firmware audit and pinning of the next COMPLETE Companion
version to the actual generated FM819 firmware.

## Required next phase — complete Companion compatibility

Current desktop application:
`B-Boy Companion Beta 1.3.8 FM818 Complete.app` remains installed
and will correctly **reject** sound writes to live FM819.

The next step is a new separate **full** Companion app based on 1.3.8
with live-only `FM-1_819` support and exact new FWSC SHA while still
accepting SHA-verified FM816/FM817/FM818 sound-profile libraries. It
must carry the in-app FM819 FWSC reference for normal/Advanced drums
to avoid macOS `Documents/GitHub` permission failures. Never modify
old backups or archive schemas, reuse previous flash-write receipts
across firmware identities or bypass verified device identity gates.

Only after matching complete Companion installation/audit may owner
optionally test FM819 with the original manufacturer updater. Preserve
known-good FM818 and FM817 firmware and separate Companion apps for
rollback. At physical trial verify full BAR/STEP, 6µs LED glow
visibility, no flicker, FX button availability, Mixer→Delay→Crush→Drum,
audio/key latency and saved-project boot before any sound restore.

**Status:** owner B155 Mac-native link passed. B156 new packaging and
its 12 dedicated offline tests await the owner's Mac run; no new FM819
package SHA is claimed before that run. No device action taken.
