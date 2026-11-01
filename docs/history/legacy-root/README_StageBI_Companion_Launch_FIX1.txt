STAGE BI — MACOS COMPANION 0.14.42 LAUNCH DIAGNOSTIC (FIX1)
========================================================
Installs no application, changes no firmware, sends no MIDI.

The Stage BI installer creates a separately named, ad-hoc-signed macOS .app.
If Finder says 'You do not have permission to open the application', that is
usually a launcher/package issue; Accessibility permission is unrelated.

From your existing repository directory:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageBI_Companion_Launch_FIX1.zip
  python3 scripts/check-companion-fm805-launch.py --check
  python3 scripts/check-companion-fm805-launch.py --repair

Then launch the exact app from ~/Applications (NOT an old Dock shortcut):
  open "$HOME/Applications/B-Boy Companion FM805 Provisioner Lab.app"

Only if the launcher's user executable bit is missing does --repair change it.
After that change, it ad-hoc re-signs the same 0.14.42 app and verifies the
signature. Refuses other bundles; never changes source 0.14.41, Gatekeeper,
quarantine, Accessibility/TCC or other app permissions. Does not request sudo.

If launch still fails, send the displayed check/repair JSON and exact macOS
error message. If macOS explicitly reports that it cannot verify the developer,
use System Settings > Privacy & Security > Open Anyway if you trust the build,
not a machine-wide Gatekeeper disable. This is distinct from an actual missing
executable bit or invalid signature. See Apple Support: https://support.apple.com/en-gb/guide/mac-help/mh40617/mac
