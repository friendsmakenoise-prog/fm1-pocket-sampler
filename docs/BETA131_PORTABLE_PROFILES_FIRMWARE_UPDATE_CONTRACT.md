# Beta 1.3.1 — portable sound profiles and safe firmware updates

11 November 2026. The goal is one practical workflow:

**Back Up Sounds → Update Firmware → Choose Profile → Restore Sounds.**

A B-BOY profile must preserve logical audio and sound data, not a
particular firmware's encrypted NOR bytes, JLFS CRCs, pad sector indices
or custom app.bin locations. Future B-BOY firmware releases must make
their sound capabilities discoverable by Companion.

## Implemented now: content portability

- companion/bboy_beta131_portable_profile.py exports a new standalone
  versioned BBOY-PORTABLE-SOUNDS-V1 folder from a SHA-verified physical
  FM816 profile. The original saved snapshot is NEVER changed.
- Contains all A/B/C slot bytes, DX7+Bass bank, and 16 sounds in
  PHYSICAL pad order (not the internal voice number). Names, original
  G.711 u-law encoded bytes, playback rates, sample durations and
  independent mono PCM16 WAVs are included. WAVs are decoded from the
  on-device u-law, not magically restored pristine original recordings.
- Every file gets a length and SHA-256, and the verifier checks exact
  manifest membership, all 16 audio names/keys, WAV sample rate,
  channel count, length and PCM decoded content, with no hidden files,
  symlinks or unverified data. No FWSC, raw BBD1 or ciphertext in the
  portable package. Original firmware identity is provenance only.
- TargetCapabilities and plan_portable_target read the portable sound
  content and a target firmware's capabilities to assess pad routing,
  playback rates, available pad capacity, A/B/C size and synth schema.
  They report which sounds need conversion or exceed target capacity.
  This is READ-ONLY and NEVER authorises physical transfers.
- companion/bboy_beta131_portable_ui.py adds Export selected profile and
  Verify a portable profile to the existing COMPLETE Companion Restore
  Sounds view. All old FM816 writers and recovery modules remain.
- scripts/install_beta131_portable_profiles_companion.py clones the
  complete installed Beta1.3.0 into a NEW, separately named
  B-Boy Companion Beta 1.3.1 Portable Profiles FM816.app with only the
  recovery-panel import/title changed and two new host-only modules.
  All prior app client source bytes are compared and retained.

## Why you cannot just remove the FM816 firmware restriction

FM816 physical USB 0x05 owns precisely 56×4096-byte sectors at
0x5A000..0x92000 inside EXECUTABLE app.bin; its backend and host code
both hard-code physical key↔voice layout, app area, sector whitelist,
original flash encryption and CRC-neutral BN25 header arrangement.

A changed firmware may move its app, change drum layout, pad capacity
or codec. Simply relaxing the hard FM816 identity/FWSC checksum gates
could overwrite running code and prevent boot. FM816 app-tail writes
are NOT power-loss atomic, and independent recovery is not proven.
The code in Beta1.3.1 changes NONE of those critical constraints.

## Future B-BOY firmware: mandatory stable logical sound service

For the NEXT firmware update, specify and independently implement a
versioned logical pad/bank protocol (e.g. reserved SysEx 0x06, precise
framing to be separately designed and tested). It must advertise:

1. Exact firmware build identity/checkable hash, ABI and compatible
   portable profile schema, not merely a human version string.
2. A/B/C slot sizes/encodings; DX7+Bass bank schemas and voice counts.
3. All 16 physical pad IDs, names, supported formats/rates and actual
   storage capacity, plus allocated/free user bank space.
4. Logical READ/WRITE/PREPARE/VERIFY/COMMIT/ABORT/RECOVER operations.
   Avoid physical app-tail offsets in Companion entirely.
5. Safe user-bank staging, atomic pointer commit or independently
   power-cut-tested recovery. No claim of power-loss atomicity unless
   it has been demonstrated on the actual chip.
6. Firmware update handoff: verified backup first; explicit install;
   reprobe the actual new firmware; validate/convert each sound; take
   another new baseline before restoration; use device-confirmed
   writes; perform full physical readback and audit.

The build pipeline must generate a firmware capability manifest and
regression-test the USB device's ACTUAL advertised capabilities against
that manifest, including negative tests: oversize audio, incompatible
formats, changed sector layout, incorrect build identity, lost power
during stage/commit, and rolling back cleanly.

If persistent user-bank space cannot be reserved on AC791N, consider
a host-created, verified merged FWSC using the new firmware's format.
But that has a different safety model and may require owner-operated
M-UPGRADE. Do not promise a generic solution without memory/boot
partition and interruption tests.

A release manifest alone is NOT write authorisation: Companion must
use an independently audited adapter with the expected live protocol
and connected build identity. Firmware with no compatible USB service
must stop cleanly.

## Restore user experience we are working toward

- User selects a named profile. Companion validates every portable
  file and probes the actual connected firmware.
- For known, supported firmware it automatically maps sounds to the
  correct physical pads, converts supported rates/codecs where needed
  (with user consent if samples are too long), and saves a full
  before-restore backup.
- It then restores using the VERIFIED target adapter, device-specific
  confirmation, per-bank CRC/readback and stop-on-error behavior.
- A/B/C, all drums, DX7+Bass and Projects retain clear separate status.
- If ANY capability/adapter is missing or a sound would be truncated,
  show a concise explanation and do not silently alter or write data.

Status today: content-level cross-version portability is implemented
and tested OFFLINE. Physically restoring a profile on a DIFFERENT future
firmware still needs that firmware's compatible transport/storage
implementation and real hardware validation. FM816 keeps its exact
current guarded restore route.

## Owner Mac host-only check (after current 1.3.0 read-only validation)

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git pull --ff-only origin feature/beta124-drum-swap
    python3 -m unittest discover -s tests/beta124 -v
    python3 scripts/install_beta131_portable_profiles_companion.py --check &&
    python3 scripts/install_beta131_portable_profiles_companion.py --install &&
    python3 scripts/install_beta131_portable_profiles_companion.py --check &&
    open "$HOME/Applications/B-Boy Companion Beta 1.3.1 Portable Profiles FM816.app"

Then Restore Sounds → choose a verified Main snapshot →
Export selected profile into a NEW folder → Verify a portable profile.
This action neither requires nor changes the FM-1 hardware.
