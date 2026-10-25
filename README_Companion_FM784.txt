B-BOY COMPANION FM-1_784 COMPATIBILITY UPDATE
================================================
Scope: native Mac app copy only. Original v0.14.30 and all project files remain untouched.

FIRMWARE: FM-1_784 (Stage M read-only diagnostic)
HOST: adds FM-1_784 alongside FM-1_783 in the existing vetted FX project-sync compatibility list.
No modified BBP1 schema, USB request opcode, CRC, sample bank validation, or flash permissions.
The new app is called "B-Boy Companion FM784.app" and is placed in ~/Applications.

FOUR TERMINAL COMMANDS:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Companion_FM784_Compatibility.zip
python3 -m unittest discover -s tests -p 'test_companion_fm784_compat.py' -v
python3 ./scripts/install-companion-fm784.py --check && python3 ./scripts/install-companion-fm784.py --install

The final command checks known Python runtime/source anchors, then copies the original
.app and ad-hoc signs the modified copy. Requires Apple's `codesign` executable.
If verification fails, it STOPS. It does not delete or alter the installed app.
If more than one original .app is present, rerun with --source-app PATH.

OPEN THE NEW APP (not original):
  open "$HOME/Applications/B-Boy Companion FM784.app"

IMPORTANT: This is for transferring your .bboyproj song into device RAM, not
for saving projects into device flash. Sending can replace unsaved device RAM.
Before sending, verify firmware identity FM-1_784, stopped transport, correct
A/B/C sample bank and the ability to back up your current song to Mac first.
No persistent writes have been authorised. Keep full-flash backups private/offline.

If the installer says 'expected actual Python resource missing/unrecognised',
the app packaging differs from the audited native host. Stop rather than
modifying a different layout; return the exact error message for a tailored patch.
