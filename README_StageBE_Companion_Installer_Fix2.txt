STAGE BE / Companion 0.14.41 DIRECT INSTALLER — FIX 2
======================================================

Problem resolved
----------------
The previous direct installer wrongly required two exact timer lines in
bboy_projectui.py. FM-1 users may have Projects / Sync text customised by
previous approved FX and firmware updates. The old host test used an overly
simple fixture, hiding this mismatch.

This revision locates ProjectSyncTab.__init__ using the Python syntax tree,
checks the required self.root, self.frame, self.buttons, self.working,
self.in_var, self.out_var and the _ports, _poll, refresh methods, and appends
only the new restore panel to the constructor. It does NOT edit any older
project handlers/buttons or relax the pinned SHA-256 checks on older modules,
the authenticated FM803 reference firmware, or already installed macOS apps.

Run on Mac from the repository root AFTER unpacking this ZIP:
  python3 scripts/install-companion-fm804-v1441-direct.py --check
  python3 scripts/install-companion-fm804-v1441-direct.py --install

The installer discovers a recognised 0.14.40 app or falls back to the
0.14.39 FM803 Project Backup app. It installs a distinct new macOS app at:
  ~/Applications/B-Boy Companion FM803-804 Project Lab.app

If the destination already exists, installation REFUSES to overwrite it.
Keep the existing versions. No firmware image is built or flashed here.

Compatibility notes
-------------------
- FM-1_803 and FM-1_804: A/B/C live receipt only. Samples are not replaced.
- Project restore uses BBP1 RAM transfer, only on explicit user action.
- FM-1_804 standalone SAVE/LOAD is a separate unverified hardware trial.
- No flash read/write/firmware update or USB MIDI operation during install.

Testing performed off-device
---------------------------
Six source-version / Projects-UI-layout scenarios, SHA-256 pin failure,
collision guard, five unsupported UI structure cases, plus actual CLI check
and install against a synthetic macOS bundle. This cannot inspect the user's
real app; --check does so on their Mac without changing it.
