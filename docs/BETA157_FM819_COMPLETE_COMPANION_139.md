# Beta157 — Complete B-Boy Companion 1.3.9 for FM819

**User-uploaded FM819 B156 ZIP verified on 15 November 2026.**
FM819 firmware is a **new experimental candidate**; owner's physically
working **FM818** and older FM817 rollback remain unchanged.

## Verified firmware evidence — actual bytes, not just manifest

Uploaded `fwsc-cbf4b11587cdd7b1f0f5fec336cc38b71ffc33f9dadb2d99447dcc31cc68dec3.zip`
contains `FM819_Beta156_FX_Return_Brighter_Glow_MANUAL_TRIAL_CANDIDATE.fwsc`
(699,956 bytes) and `Beta156_FM819_Reviewed_Package.json`.

The archived .fwsc SHA-256 is **exactly**:
`cbf4b11587cdd7b1f0f5fec336cc38b71ffc33f9dadb2d99447dcc31cc68dec3`.

Independently decoded/decrypted and checked from the uploaded FWSC:
- Physical firmware product identity **FM-1_819**, JieLi chip **AC791N**.
- UFW header CRC and member-list CRC valid; all eight members correctly
  bounded; flash, OTA and tail member CRCs valid.
- Original JLFS `app_area_head`, `app.bin`, `cfg_tool.bin` and VM
  header CRCs valid. App and area data CRCs valid.
- `[0x4120,0x4120+346000)` is the native app, containing exactly two
  `FM-1_819` identity markers. Revert only those to `FM-1_994`
  and native SHA-256 matches Mac JieLi linked **exactly**:
  `5c6815c8efbb40065f630cf0566c48ea4701f1347b113023473e981938d9e9c7`.
- App-to-BBD1 gap is **5,968 bytes**, completely `0xFF`.
- Entire BBD1 original drum bank SHA-256:
  `93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db`.
- Firmware manifest confirms 6,000 ns glow, Mixer→Delay→Crush→Drums
  intent and reported 10,896 bytes free static RAM. **Visual and
  performance behaviour on actual FM819 hardware remains untested.**

Known-good FM818 FWSC SHA:
`88b43a9c9794b5b931c65ef38733189bb8a0b25e01091c5f0d1499541391e039`.

## Full Companion upgrade, not a separate lab

Branch: `feature/fm819-b157-full-companion-v139`.
Installer: `scripts/install_beta157_fm819_complete_companion_v139.py`.
Target: `~/Applications/B-Boy Companion Beta 1.3.9 FM819 Complete.app`.

The installer clones **the owner's installed, complete 1.3.8 FM818 app**,
not a freshly rebuilt partial app. Earlier 1.3.4–1.3.8 apps, old
sound libraries/projects, local firmware review folders and on-device
FM818 remain untouched.

| Feature | FM819 v1.3.9 contract |
|---|---|
| Crate, wave/sample editor, native recorder, Mixer | Inherit complete installed 1.3.8 Python modules; unrelated modules byte-identical |
| A/B/C one-shot / three-slot batch | Existing physical writer with strict live FM-1_819 identity |
| DX7 + Bass | Existing bank formats, exact physical-readback sender with strict FM-1_819 identity |
| 16-pad drums | Existing NOR 0x05 writer/guard, exact B156 FM819 FWSC SHA and unchanged BBD1 drum bank |
| Normal and Advanced drum panels | App-owned `fm819_verified/` reference file; no default `~/Documents/GitHub` path |
| Drum write receipts | Independent `Beta157_FM819_Drum_Backups` tree, not FM818 receipts |
| Backup library / restored profiles | **Read-only** acceptance of original FM816, FM817 and FM818 profile identity markers and SHA-verified snapshots; new live FM819 backups only |
| Archive compatibility | Existing immutable `BBOY-FM816-PROFILE-BACKUP-V1` schema, `FM816-RAW-SAMPLE-ULAW-76800` codec and `BBOY-FM816-EXACT-PAD-0x05` wire ABI |
| Full Restore Profile / Quick Compare | Pre-restore physical backup, read-only comparison and same HOME+SELECT-protected FM819 writers |
| Projects / BBP1 | FM819-gated RAM write; same read-only project backup and threaded CoreMIDI port scan |
| Older firmware resources | Exact previously bundled `fm817_verified` and `fm818_verified` FWSC references preserved byte-for-byte for rollback |

The desktop installer does not flash firmware and uses no MIDI, USB,
NOR, M-UPGRADE or physical FM-1 device. It:
1. Audits the owner's **actual installed 1.3.8 full runtime**, including
   all existing `*.py` modules and exact original SHA-pinned FWSC.
2. Retargets only approved current live routes from FM818 to FM819,
   updating archival readers explicitly to add **FM818** as a third
   supported historical marker, without broad write-ID bypasses.
3. Rechecks every updated Python module, mandatory sounds, project,
   portable, drum and MIDI invariants before copying anything.
4. Independently verifies exact 699,956-byte FM819 FWSC, decoded
   firmware/native SHA, app CRC, BBD1 bank and gap.
5. Copies the *entire* prior application to a separate staged 1.3.9
   app and embeds the reviewed FM819 FWSC **inside app resources before
   native Mac signing**.
6. Confirms all nonpatched original runtime modules are byte-identical,
   both earlier firmware resources are preserved and the new embedded
   FM819 firmware hash matches.
7. Refuses to overwrite an existing 1.3.9 application; if it already
   exists, use `--check`, not repeated installation.
8. Reuses the installed 1.3.8's tested native launcher/signing route.

## Mac commands — first tests and preflight, no hardware changes

Preserve all Git-ignored review builds and archive files.
In the repo checkout:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm819-b157-full-companion-v139

python3 -m unittest discover -s tests/beta124 \
  -p 'test_beta157_fm819_complete_companion_v139.py' -q && \
python3 scripts/install_beta157_fm819_complete_companion_v139.py --check
```

The `--check` reads the FM819 B156 .fwsc from the existing Mac
Git-ignored build folder. If it cannot access the default path,
an independently copied exact FWSC may be specified with
`--firmware "/absolute/path/to/FM819_Beta156_FX_Return_Brighter_Glow_MANUAL_TRIAL_CANDIDATE.fwsc"`.
A ZIP is not an FWSC; all hashes remain mandatory.

Only if tests + `--check` both pass:

```bash
python3 scripts/install_beta157_fm819_complete_companion_v139.py --install && \
python3 scripts/install_beta157_fm819_complete_companion_v139.py --check && \
open "$HOME/Applications/B-Boy Companion Beta 1.3.9 FM819 Complete.app"
```

Post-install `--check` verifies its app-owned FWSC resource without
accessing the repo. **While the unit still runs FM818, the new 1.3.9
Companion must correctly refuse live sample/drum/project writes.** Use
1.3.8 for the current FM818 device.

## Later owner hardware trial (separate manual action)

Only after the complete 1.3.9 tests, installation and SHA verification
pass, and FM818 rollback FWSC plus recent physical sounds backup exist:

- Manually install reviewed FM819 candidate using the owner's
  existing manufacturer updater, not the Companion installer.
- Check first boot and actual physical version FM-1_819.
- Confirm steady brighter 6µs dim/bright balance, functional FX dim
  indicator, Mixer→Delay→Crush→Drum navigation and complete BAR/STEP
  text. Verify audio, keys/encoders, playback and save/reload.
- With full 1.3.9, test read-only Quick Compare and preview against
  the original FM816/FM817/FM818 backup archive.
- Make a Before Restore snapshot. Try ONE backed-up disposable
  A/B/C sample with physical HOME+SELECT and readback before a
  complete sound restoration.
- If a hardware regression occurs, retain the installed 1.3.8 + FM818
  firmware and original restored sound backup for rollback.

Owner defers deliberate power-cut fault injection in this reversible
experimental build; ordinary boot/restore/audio verification still
applies.

**Status:** FM819 FWSC independently verified from upload. New B157
full-Companion installer and 18 focused regression tests committed;
new owner Mac install/preflight and hardware FM819 verification are
**not yet reported**. No new device writes by this process.
