# Beta160 — Complete Companion 1.3.10 for the FM820 candidate

## Device and firmware status (15 November 2026)

- Owner physically installed FM819 with complete Companion 1.3.9,
  reported working backups, project operations and stable LEDs.
- B158 source and native Mac link passed (14 tests); new native
  FM820 application 346,016 bytes, 10,896 bytes free static RAM,
  5,952-byte separation before BBD1 drum bank.
- B159 actual owner ZIP supplied:
  fwsc-3ace31c3409134b10bfe6e89f8247ee74a69f808bca7922dbebeeec03cf43bb5.zip.
- Independently decoded B159 firmware bytes from ZIP:
  FM-1_820 / AC791N, 699,956 bytes,
  SHA-256 3ace31c3409134b10bfe6e89f8247ee74a69f808bca7922dbebeeec03cf43bb5.
  UFW header/list, flash/OTA/tail and four JLFS row CRCs passed;
  app/area data CRC passed. Reversing exactly two FM-1_820 identity
  markers recovered native SHA
  2fe577532a2568ea63345396d31a90369b63b5d5f45f74fe4e0b740d8ac3c3c4.
  The complete BBD1 bank matched the original SHA
  93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db.
  The full 5,952-byte remaining code-to-bank margin was FF.
  Four ancillary UFW row CRC fields do not match simple CRC16:
  the existing Stage AZ parser validates flash/OTA/tail instead; do
  not mislabel these ancillary rows as independently CRC verified.
  The exact FM819 parent FWSC was not co-uploaded for a complete
  byte-for-byte parent/candidate differential check; the B159 packager
  requires the SHA-pinned real FM819 source/firmware on the owner's Mac.
- **FM820 has not been flashed or physically tested**. None of this
  approves flashing, NOR transfers or power-cut experiments.

## B160 complete Companion — full app, NOT a lab

Branch: feature/fm820-b160-full-companion-v1310.
Based on the Beta157 **complete 1.3.9 app** lineage, not on the separate
firmware-only B159 branch. The exact B159 firmware SHA binds the two.

New installer:
scripts/install_beta160_fm820_complete_companion_v1310.py

New regression suite:
tests/beta124/test_beta160_fm820_complete_companion_v1310.py

Source required:
~/Applications/B-Boy Companion Beta 1.3.9 FM819 Complete.app

New separate destination (never overwrite):
~/Applications/B-Boy Companion Beta 1.3.10 FM820 Complete.app

- Validates the entire installed 1.3.9 source app with the existing
  B157 full Companion audit, including all prior FM817/818/819 bundled
  rollback firmware resources.
- Rewrites only approved current live write routes, from exact
  FM-1_819 to exact FM-1_820, preserving original 0x05 transport
  ABI, sound banks, Project BBP1, A/B/C triple restore, DX7+Bass,
  16 drums, drum source readback, full profile restore, Quick Compare,
  native recorder/editor, Tk MIDI worker and shared CoreMIDI lock.
- Allows archived verified FM816, FM817, FM818 and FM819 profiles
  **offline only**. New physical source/sink actions accept FM-1_820.
  The original profile schema and ULAW 76,800-byte codec are unchanged.
- Pins FM820 normal and Advanced drum firmware references to app-owned
  fm820_verified/ resources, and exact B159 firmware SHA;
  receipts use a separate Beta160_FM820_Drum_Backups directory.
- Confirms the exact firmware UFW/AC791N identity, native hash,
  JLFS app/area CRC, unchanged full BBD1 sound bank and code-to-bank
  margin before cloning.
- Clones complete 1.3.9, checks all nonpatched Python modules remain
  byte-identical, preserves original FM817/FM818/FM819 resources,
  writes only to an isolated new staging app, bundles B159 FWSC before
  signing using existing native launcher signer, audits everything
  again and atomically renames the staged app.
- No physical device access, USB, MIDI, NOR or firmware flashing in
  either --check or --install.
- Existing FM819 firmware, Companion 1.3.9 and all libraries/projects
  remain unchanged.

## Owner Mac commands — review and compatibility preflight first

The B159 review package already exists in your Mac ignored build tree.
Do not remove or regenerate build folders merely to switch branches.

~~~bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm820-b160-full-companion-v1310

python3 -m unittest discover -s tests/beta124 \
  -p 'test_beta160_fm820_complete_companion_v1310.py' -q && \
python3 scripts/install_beta160_fm820_complete_companion_v1310.py --check
~~~

If the new branch exists, switch it and use git pull --ff-only.
If the FWSC is unavailable at the default ignored path, extract the
single exact FWSC from the B159 ZIP into an accessible local path
and pass --firmware "/absolute/path/to/extracted.fwsc" for preflight,
install and check. Never pass the ZIP itself to --firmware.

Only after successful regression and --check, a separate opt-in install:

~~~bash
python3 scripts/install_beta160_fm820_complete_companion_v1310.py --install && \
python3 scripts/install_beta160_fm820_complete_companion_v1310.py --check && \
open "$HOME/Applications/B-Boy Companion Beta 1.3.10 FM820 Complete.app"
~~~

With FM819 still installed on hardware, Companion 1.3.10 must refuse
all *live writes*, while read-only historical archive access remains.
Continue using 1.3.9 for FM819 until an explicitly authorised FM820
physical test; do NOT flash from the Companion install.

## Later physical FM820 acceptance (fresh specific approval required)

Retain current complete 1.3.9 FM819 app/firmware and independently
verified backups as rollback. Once the complete 1.3.10 app is
installed/audited, owner may decide to install the exact B159 reviewed
FM820 FWSC with the manufacturer M-UPGRADE tool. Check boot/firmware
identity, Mixer FX returns to Mixer, Drum FX returns to Drum,
Sequencer FX=Quantize when available, FX dark during Tools/recording,
steady 6us LED glow, full BAR/STEP text, audio, project power-cycle
persistence, and read-only Companion 1.3.10 identity/backups.
Only after that consider a small backed-up disposable transfer.

Status on branch creation: source and tests committed; GitHub CI /
owner Mac --check / installer sign and install yet to be confirmed.
