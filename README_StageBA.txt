STAGE BA — COMPANION 0.14.38 / FM-1_803 (NO FIRMWARE FLASH)
========================================================
WHAT THIS DOES:
- Clones EXACT installed Companion 0.14.37 as a SEPARATE app.
- Recognises FM-1_803 in THE CRATE live link (identity only, not flash ownership).
- Adds user-clicked, three-slot A/B/C USB CRC receipt rehearsal on FM-1_803.
- Keeps FM-1_791-only Sample A receipt test unchanged.
- Adds working OFFLINE sound vault controls for pad WAVs, DX7 .syx, bass JSON,
  and a validated 50-voice DX7 VMEM bank builder.
- Implements phrase swap choice safety and drum note/step preservation intent.
- Corrects new app header/title to 0.14.38 / FM-1_803 USB Lab.
- Does NOT enable project sync for FM-1_803: the device's SAVE flash driver is
  locked. A successful old project read is NOT proof of current song backup.
- Does NOT enable sample activation, NOR writes or on-device sample replacement.

FOUR MAC COMMANDS (after placing ZIP in Downloads):
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageBA_Companion_v01438_FM803_ABC_SOURCE.zip
bash scripts/run-stageba-macos.sh
python3 scripts/install-companion-fm803-v1438.py --install

NEW APP:
~/Applications/B-Boy Companion FM803 USB Lab.app

YOUR CURRENT 0.14.37 COMPANION IS NOT MODIFIED.
If the --check step says the 0.14.37 source differs, STOP and upload the log.
Do not change the expected hashes or patch a different app blindly. An optional
--source-app '/path/to/original.app' is available if the old app was moved.

HOW TO REHEARSE A/B/C on REAL FM803:
- Launch NEW app via Finder, open Projects / Sync, refresh ports and select
  MIDI IN/OUT connected to the FM-1 (CoreMIDI names may be arbitrary).
- In The Crate, prepare audio with A/B/C Sample editor (exact 76,800-byte
  .ulaw and metadata). Stop transport/preview and release held keys.
- Select A, B or C in the new FM-1_803 / USB RECEIPT section.
- Click REHEARSE USB TO FM-1_803. Confirm the explicit warning.
- Expect 2,400 individual acknowledgements and a verified CRC, with NO
  audible change. This does NOT back up samples or verify flash hot-swapping.
- If the unit is busy, transfer will stop safely; stop transport and retry.

OFFLINE SOUND VAULT:
- The Crate now has PREPARE DRUM PAD, ADD DX7 .SYX, ADD BASS BANK,
  BUILD 50 DX7 VOICES. Sound files are staged in local folders.
- Drum PAD MIDI notes, steps, FX and assignments on hardware are untouched.
- No sound-bank uploads or hardware patch swaps are implemented yet.
- Phrase swap policy: only blank/new projects initially, with options
  Back Up & Replace / Replace Anyway / Cancel (no backup requirement for
  Replace Anyway). Actual replacement unavailable until approved firmware.

KNOWN LIMIT:
FM-1_803 plays and its BBX1 receipt service is tested. Its OEM project
SAVE writer is disabled and its original geometry provides no authorised
single-copy NOR sample swap allocation. Project Sync remains blocked for FM803
until a verified RAM snapshot/restore protocol is implemented in firmware.
Keeping the old project-sync version gate is intentional and protects backups.
