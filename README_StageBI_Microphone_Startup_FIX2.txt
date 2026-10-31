FM-1 B-Boy Companion Stage BI: MICROPHONE STARTUP FIX2
2026-10-31

ROOT CAUSE (confirmed against GitHub-native ObjC host):
The Objective-C host runs BBMicAccess() before starting Python/Tk and exits
with an alert + return 3 if microphone permission is anything but authorized.
Cloned 0.14.40+ applications have distinct CFBundleIdentifier values and
therefore do not inherit 0.14.39's granted privacy status. A TCC reset did
not fix the user's denial; the host gate itself must not block MIDI/projects.

FIX:
- Clone exact installed 0.14.42 FM805 Provisioner Lab app to a new Mic-Safe Lab app.
- Verify PINNED exact 0.14.42 Python modules and native host source structure.
- Remove the startup permission REQUEST and startup permission ERROR EXIT.
- Retain read-only authorizationStatusForMediaType (for recording diagnostics).
- Leave everything else in native launcher and all Python feature code intact.
- Compile native ObjC launcher on Mac for all original host CPU architectures.
- Re-sign cloned bundle ad hoc and verify its signature, preserving bundled
  AudioInput.entitlements when present. Keep NSMicrophoneUsageDescription intact.
- Do NOT reset privacy permissions, disable Gatekeeper, overwrite existing
  Companion versions, change EVO settings, transmit USB/MIDI or flash FM-1.
- Recording access is STILL protected by macOS. A separate explicit on-demand
  permission request may be necessary when implementing the future Record UI.

TERMINAL: FOUR COMMANDS
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_StageBI_Companion_Microphone_Startup_FIX2.zip
 python3 scripts/install-companion-fm805-micsafe.py --check
 python3 scripts/install-companion-fm805-micsafe.py --install && open "$HOME/Applications/B-Boy Companion FM805 Mic-Safe Lab.app"

SOURCE:
 ~/Applications/B-Boy Companion FM805 Provisioner Lab.app
DESTINATION:
 ~/Applications/B-Boy Companion FM805 Mic-Safe Lab.app

On any STOP, do not try --install after --check fails. Do not chmod -R,
modify TCC databases, or use sudo. Original app remains untouched.

VALIDATION:
 8 focused Linux-host tests PASS: exact source pins, startup gate removal,
 source refusal, clone and Info.plist preservation, source immutability,
 mock codesign + no-overwrite. Real macOS compile/launch pending user test.

EXPLICITLY UNCHANGED:
 FM-1_805 provisioning source, FM-1_804 on-device SAVE, BBX1 receipt,
 BBX2 upload CLI, Project Sync, backup/restore, sample vault, original apps.
