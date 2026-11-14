# Beta154 — Complete B-Boy Companion 1.3.8 for experimental FM818

**Owner-uploaded Beta153 archive reviewed 14 November 2026.**
This is a MAC COMPANION upgrade **first**; the currently installed
and physically confirmed flicker-free **FM-1_817** remains unchanged.

## Actual uploaded firmware evidence

Archive:
`fwsc-88b43a9c9794b5b931c65ef38733189bb8a0b25e01091c5f0d1499541391e039.zip`.

Inside the archive:
- `FM818_Beta153_Seq_Text_LED_Dim_MANUAL_TRIAL_CANDIDATE.fwsc`,
  699,956 bytes, exact SHA-256
  `88b43a9c9794b5b931c65ef38733189bb8a0b25e01091c5f0d1499541391e039`.
- `Beta153_FM818_Reviewed_Package.json`, whose firmware SHA, native
  report, RAM and gap agree with the bytes.

Independent reader validation on the uploaded bytes, not just trusting
the filename/JSON:
- product identity decodes to **FM-1_818**;
- JieLi AC791N UFW eight-member header CRC, member-list CRC and
  flash.bin/ota.bin/tail.bin member CRC are valid;
- all four JLFS row-header CRCs, application and app-area data CRCs
  verify after decrypting the 0x93000 flash member;
- both native application identity anchors are FM-1_818;
- reverse-retagged original app SHA-256 =
  `d23c8166e0b34b397edb14bbd1b5fcce686bf39d01958325db1f5d5b4e4ce097`,
  precisely the B152 Mac-linked report;
- static BBD1 drum bank SHA-256 =
  `93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db`;
- native app 345,920 bytes, 10,896 RAM free and 6,048 bytes reserved
  before BBD1, consistent with owner's Jieli link.

**This is offline firmware integrity, NOT permission to flash or a
physical demonstration of dim LED behaviour.** The known-good working
FM817 owner SHA for rollback is
`d6b9f2ea38d4061d6c703129841b036af50c7f70017f826018e48864dcbd1b19`.

## Complete Companion 1.3.8, never a separate lab

Branch: `feature/fm818-b154-full-companion-v138`.
Installer: `scripts/install_beta154_fm818_complete_companion_v138.py`.

Create a **separate signed, COMPLETE** app:
`~/Applications/B-Boy Companion Beta 1.3.8 FM818 Complete.app`
by cloning the owner-installed 1.3.7, without overwriting or modifying
1.3.4, 1.3.5, 1.3.6, 1.3.7, backups, songs, restored sounds, or hardware.

| Workflow | Compatibility contract |
|---|---|
| Crate, Sample Editor, Recorder | Full inherited modules copied, unchanged unless an explicit UI identity patch |
| A/B/C one-slot, three-slot batch | Existing guarded 0x03 writers, live FM818 only |
| DX7 + Bass | Existing 0x04, 50+10 bank readers/writers, live FM818 only |
| 16 drums | Existing 0x05 and physical readback, SHA-pinned exact B153 package and retained original BBD1 checksum |
| Drum workflow | Bundled in-app **FM818** FWSC by default; current drum receipts stored in new `Beta154_FM818_Drum_Backups`, not reusing FM817 write receipts |
| Full Restore Profile | Old SHA-verified FM816 or FM817 backup input allowed; live USB captures/new backup exclusively FM818; Before Restore physical snapshot unchanged |
| Backup library | Existing FM816 and FM817 `device_identity` markers accepted read-only; new snapshots use FM818; no migration/relabel/rewrite |
| Archived format | Keep `BBOY-FM816-PROFILE-BACKUP-V1` schema and `FM816-RAW-SAMPLE-ULAW-76800` codec exactly |
| Portable profile | FM818 firmware target + exact hash; keep the unchanged FM816-named wire-ABI for archive interoperability |
| Projects | FM818-gated BBP1 RAM uploader; same read-only backup/downloader and MIDI background worker |
| Bank Transfer / MIDI | Inherit locked CoreMIDI worker enumeration; preserve A/B/C batch, DX7 and quick diagnostics |
| FM817 firmware rollback | Previously bundled exact B148 FM817 FWSC is retained byte-for-byte inside the cloned app (never made the FM818 default) |

### Physical firmware and safety boundaries

- The new installer **only copies/signs a desktop app**, verifies
  the exact uploaded-derived B153 firmware and embeds it in app
  resources. No real FM-1 device is connected, touched or flashed.
- The new companion is strictly pinned to **FM-1_818** live devices.
  It will not write sounds to the current FM817 instrument. Use
  **existing 1.3.7** with FM817; use **new 1.3.8** only after an
  intentional, separate owner FM818 firmware trial.
- The old B151 macOS permission issue is avoided: normal drum/restore
  operations find the verified FM818 reference under the app's own
  `fm818_verified/` resources, not in `Documents/GitHub`.
- The first `--check` uses the original B153 output on your Mac.
  The `--check` **after installation** validates the embedded
  reference and no longer needs the GitHub build folder.
- Full source AST and active route audit runs on every `*.py`
  module in the ACTUAL full app, not just isolated fixtures.
- Original 1.3.7 runtime source is audited before changes. Afterward
  1.3.8's independent audit checks all live FM818 gates, historical
  reader changes, exact drum/firmware hash, page, transport and
  Tk worker preservation. Unmodified modules remain byte-identical.

## Mac commands: focused tests, read-only precheck, then separate install

The user has already generated the exact Beta153 firmware on their Mac.
The Git-ignored `hardware/ac791n/build` files are preserved through
switching between these GitHub branches.

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm818-b154-full-companion-v138

python3 -m unittest discover -s tests/beta124 -p 'test_beta154_fm818_complete_companion_v138.py' -q && \
python3 scripts/install_beta154_fm818_complete_companion_v138.py --check
```

If that outputs PASS, install the separate complete app:

```bash
python3 scripts/install_beta154_fm818_complete_companion_v138.py --install && \
python3 scripts/install_beta154_fm818_complete_companion_v138.py --check && \
open "$HOME/Applications/B-Boy Companion Beta 1.3.8 FM818 Complete.app"
```

The app will open with its original complete Crate/Restore Sounds UI.
While hardware remains on FM817, **do not use 1.3.8 to send samples**.
Use old 1.3.7 and its now verified physical restore functionality
instead.

If a STOP appears, stop and share the **complete STOP message**.
Never blindly bypass an ID/hash mismatch, relabel an archive or run
an unreviewed firmware update. If the Terminal can't access the
reviewed B153 build file, `--firmware /absolute/path/to/verified.fwsc`
may be given; it must still match the pinned SHA exactly. Do not
try to use the ZIP as a FWSC path.

## Next hardware trial once full app has passed

1. Keep known-good FM817 FWSC and backed-up project/sounds accessible.
   Use a non-irreplaceable song and close extra Companion instances.
2. Independently decide to install the reviewed FM818 firmware using
   the owner's manufacturer updater; this installer cannot do so.
3. Check first boot, steady/contrasted dim LED behaviour on each
   functional page, BAR/STEP full-height caption on Drum SEQ,
   responsiveness to rapid presses, audio latency and project/song.
4. Use **new 1.3.8** to read device ID FM-1_818 and run read-only
   Quick Compare against the same verified FM816/FM817 archive.
5. Try one backed-up disposable A/B/C sample transfer with physical
   HOME+SELECT and readback. Only then consider full restore.
6. On hardware problems, use the saved original FM817 firmware and
   complete 1.3.7 app to roll back.

Owner deliberately defers deliberate power-cut fault injection for
these reversible experiments. Ordinary physical play, recovery,
sample integrity and boot checks remain relevant.

**Status:** uploaded FM818 binary independently inspected;
1.3.8 full installer and 18 focused offline tests committed.
**Mac installer/test PASS and physical FM818 trial still pending**.
