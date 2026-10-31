Stage BI / Companion 0.14.42 / Library Startup FIX1
================================================

PROVEN from user's Companion.log:
  PermissionError: [Errno 1] Operation not permitted:
  ~/Documents/FM1 B-Boy/Bank Library
  bboy_companion.py -> _refresh_library -> bboy_banklibrary.entries -> Path.iterdir

The new native microphone-safe application now launches far enough to run Python.
The x86_64 rtmidi import warning is unrelated: Python arm64 was selected and MIDI
ports Felucca were detected successfully.

This is a selective UI and startup-path fix, NOT a TCC/privacy override:
- Clone the existing signed B-Boy Companion FM805 Mic-Safe Lab.app.
- Modify only bboy_companion.py in the copied application's Python runtime.
- Handle PermissionError in Bank Library and Recordings directory scans without
  preventing the rest of the Companion interface from opening.
- Add Choose Bank Library... button in the A/B/C Sampler bank library area;
  it uses a normal native macOS folder chooser and does not move or copy banks.
- Verify the recognized 0.14.42 title, Bank Library handlers, and SHA-256 pins
  for crate, live USB receipt, and project backup/restore modules.
- Re-sign and verify the new app using existing native executable. There is NO
  native recompile, SDK lookup, USB access, firmware build, or flash command.
- Keep all older apps, original mic-safe app, bank snapshots, recording files,
  FM-1 firmware, MIDI settings, and mic privacy preferences untouched.

The new app is:
  ~/Applications/B-Boy Companion FM805 Library-Safe Lab.app

Four Mac Terminal commands:

  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageBI_Companion_Library_Startup_FIX1.zip
  python3 scripts/install-companion-fm805-librarysafe.py --check
  python3 scripts/install-companion-fm805-librarysafe.py --install && open "$HOME/Applications/B-Boy Companion FM805 Library-Safe Lab.app"

If it opens but the bank list remains empty, look in the A/B/C Sampler tab for
"Choose Bank Library...", select your existing Bank Library folder, and accept
macOS access if requested. No bank contents are changed. If the folder picker
still reports denied, use System Settings > Privacy & Security > Files & Folders
to check access for the app and Python. Do not grant Full Disk Access by default.
A blocked folder should no longer close the whole app. The saved bank library
remains in place, never deleted or migrated. The initial trial can proceed with
FM-1_805 only after the firmware itself boots and passes SAVE/LOAD tests.

No macOS GUI or signing could be tested in this container; test suite covers
source transformation, exception behaviour, denial handling, clone safety,
identity, and tamper rejection. If the Mac --check stops, provide its output.
