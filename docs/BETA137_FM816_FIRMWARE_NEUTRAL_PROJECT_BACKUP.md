# Companion 1.3.3 — version-neutral *read-only* project backup

**Owner report:** on Thursday 12 November 2026, actual FM-1_816 owner
saw Projects > Save FM-1 song to Mac stop with
`STOP: unsupported firmware FM-1_816; FM-1_751..778 and
FM-1_783/784/785/790 supported` in installed Companion 1.3.2.

Root cause: the full Companion installation chain deliberately retained an
FM790-era Project Sync firmware allow-list while independently upgrading
sound backups, sample/ABC, DX7/Bass and drum transport for FM816.

## New read-only behaviour

- New **complete and separate** Companion 1.3.3 installed from 1.3.2
  (installer never overwrites its source or any existing destination).
- **Only** Projects > Save FM-1 song to Mac uses
  `bboy_beta137_project_backup.get_from_device`.
- Before and after the read, probe the exact connected FM-1 MIDI
  identity and refuse a changed identity.
- No hard-coded list of individual FM-1_### revisions for *reading*;
  accept the FM-1 namespace and then validate the device's actual
  BBP1 project record.
- Only project `0x10` STATUS and `0x11` READ_CHUNK
  opcodes can be called; each request gets the existing nonce/reply
  validation, exact chunk index, length and bank digest check.
- Accept only validated BBP1 version 1, 7/8 canonical sections,
  correct length/CRC32, matching bank SHA and structurally valid
  36/78-byte mixer/FX payload. Unknown future record formats STOP;
  they are **not** guessed or silently converted.
- The existing `bboy_projectfile.save_file` remains responsible
  for atomic, non-overwriting desktop .bboyproj archives.
- **Send project to FM-1 remains unchanged and restricted.** Device
  identity alone never authorises destructive RAM uploads. It is
  correct for the new 1.3.3 app to continue refusing uploads to an
  unaudited model; this fix concerns BACKUP only.
- All Companion 1.3.2 sample/drum/DX7/ABC transfer, portable-profile
  backup, Quick Compare and full sound restoration modules remain
  byte-exact; no firmware or physical sound writes.

## Installing on the Mac (AFTER CI passes)

The FM816/MPC-theme experimental firmware branch is independent.
From the existing Mac repository, preserve any local edits, then:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/beta137-project-backup-readonly
python3 -m unittest discover -s tests/beta124 -q
python3 scripts/install_beta137_future_project_backup_companion.py --check
python3 scripts/install_beta137_future_project_backup_companion.py --install
python3 scripts/install_beta137_future_project_backup_companion.py --check
open "$HOME/Applications/B-Boy Companion Beta 1.3.3 Project Backup FM816.app"
```

If the local branch already exists use
`git switch feature/beta137-project-backup-readonly` and
`git pull --ff-only origin feature/beta137-project-backup-readonly`.
No force resets. 1.3.2 remains installed and unchanged.

## Owner physical test

1. Stop the FM816 transport, release any held notes, and complete
   the existing on-device project SAVE process if needed.
2. In the new Companion, use Projects > **Save FM-1 song to Mac**,
   choose a previously nonexistent `.bboyproj` filename.
3. Confirm that the complete BBP1 record was read and saved.
   Open the file in Companion to verify its manifest/checksums.
4. No project **upload**, firmware update, sample/drum transfer,
   restore operation or M-UPGRADE is involved.

If the device replies with an unfamiliar BBP1 record format,
the new app must STOP without creating a project file.
Capture the error for a targeted compatibility analysis.

The new app has **not yet** been used for a real FM816 project read
or a Mac installer smoke test; host CI alone is insufficient to
claim physical success.
